/*
 * bench_scale.c -- many-core, single-node throughput/latency sweep point (A3-2, issue #53).
 *
 *   bench_scale POLICY REQUESTS.tsv --threads N --cpus C0,C1,... \
 *               [--duration SECONDS] [--warmup SECONDS] [--sample-every K]
 *
 * One compiled Yog is shared by N worker threads (yog_check() is documented as
 * safe to call concurrently once limits are set).  Worker i is pinned to the
 * i-th CPU of --cpus.  All workers start together at a barrier, run a warm-up
 * period, then count decisions for --duration seconds.
 *
 * Every decision is compared with the expected decision from the request file,
 * so a concurrency bug shows up as a mismatch rather than as a fast number.
 * Every K-th call is timed and recorded in a per-thread log-linear histogram
 * (about 6% bucket resolution); timing every call would distort throughput.
 *
 * REQUESTS.tsv: one request per line, tab separated:
 *   label  actor  action  resource  expected(ALLOW|DENY|REQUIRE_APPROVAL)
 *
 * Output: one JSON object on stdout.  The exit status is non-zero on any usage
 * error, compile error, evaluation error or decision mismatch, so a driver
 * cannot mistake a broken run for a measurement.
 *
 * Linux only (CPU pinning via pthread_setaffinity_np, peak RSS via /proc).
 */

#define _GNU_SOURCE

#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "api/yog.h"

#define MAX_THREADS 256
#define HIST_BUCKETS 640 /* 32 exact buckets + 38 octaves x 16 sub-buckets */

typedef struct {
    char *label;
    char *actor;
    char *action;
    char *resource;
    YogDecision expected;
} Request;

typedef struct {
    /* inputs */
    int index;
    int cpu;
    Yog *yog;
    const Request *requests;
    size_t request_count;
    uint64_t warm_end_ns;
    uint64_t end_ns;
    unsigned sample_every;
    pthread_barrier_t *barrier;
    /* outputs */
    uint64_t ops;         /* decisions completed inside the measured window */
    uint64_t errors;      /* yog_check returned false */
    uint64_t mismatches;  /* decision differs from the expected one */
    uint64_t samples;
    uint64_t max_ns;
    int pin_error;
    uint64_t hist[HIST_BUCKETS];
} Worker;

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000u + (uint64_t)ts.tv_nsec;
}

/* Log-linear bucket: exact below 32 ns, then 16 sub-buckets per power of two. */
static size_t bucket_of(uint64_t ns)
{
    int msb;
    uint64_t sub;
    size_t idx;
    if (ns < 32u) return (size_t)ns;
    msb = 63 - __builtin_clzll(ns);
    sub = (ns >> (msb - 4)) & 0xFu;
    idx = 32u + (size_t)(msb - 5) * 16u + (size_t)sub;
    return idx < HIST_BUCKETS ? idx : HIST_BUCKETS - 1u;
}

/* Representative value of a bucket: its midpoint. */
static double bucket_value(size_t idx)
{
    size_t octave;
    size_t sub;
    double width;
    if (idx < 32u) return (double)idx;
    octave = (idx - 32u) / 16u + 5u;
    sub = (idx - 32u) % 16u;
    width = (double)(1ull << (octave - 4u));
    return (double)(16u + sub) * width + width / 2.0;
}

static double percentile(const uint64_t *hist, uint64_t total, double q)
{
    uint64_t target = (uint64_t)((double)total * q);
    uint64_t seen = 0;
    size_t i;
    if (total == 0) return 0.0;
    if (target >= total) target = total - 1u;
    for (i = 0; i < HIST_BUCKETS; ++i) {
        seen += hist[i];
        if (seen > target) return bucket_value(i);
    }
    return bucket_value(HIST_BUCKETS - 1u);
}

static void *worker_main(void *arg)
{
    Worker *w = (Worker *)arg;
    cpu_set_t set;
    size_t next;
    unsigned counter = 0;
    uint64_t now;
    bool measuring = false;

    size_t cpu = (size_t)w->cpu;

    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    w->pin_error = pthread_setaffinity_np(pthread_self(), sizeof(set), &set);

    pthread_barrier_wait(w->barrier);

    /* Stagger the starting request so threads do not run in lockstep. */
    next = ((size_t)w->index * 7u) % w->request_count;

    for (;;) {
        const Request *req = &w->requests[next];
        YogResult result;
        YogError error;
        bool ok;
        bool timed;
        uint64_t t0 = 0;

        if ((counter & 63u) == 0u) { /* read the clock only every 64 calls */
            now = now_ns();
            if (now >= w->end_ns) break;
            measuring = now >= w->warm_end_ns;
        }
        counter++;

        timed = measuring && (counter % w->sample_every) == 0u;
        if (timed) t0 = now_ns();
        memset(&result, 0, sizeof(result));
        ok = yog_check(w->yog, req->actor, req->action, req->resource, NULL, false, &result, &error);
        if (timed) {
            uint64_t dt = now_ns() - t0;
            w->hist[bucket_of(dt)]++;
            w->samples++;
            if (dt > w->max_ns) w->max_ns = dt;
        }
        if (measuring) {
            w->ops++;
            if (!ok) w->errors++;
            else if (result.decision != req->expected) w->mismatches++;
        } else if (!ok || result.decision != req->expected) {
            /* Correctness is checked during warm-up too; count it, never ignore it. */
            if (!ok) w->errors++; else w->mismatches++;
        }
        if (ok) yog_result_free(&result);

        next++;
        if (next == w->request_count) next = 0;
    }
    return NULL;
}

static char *read_file(const char *path, size_t *length)
{
    FILE *file = fopen(path, "rb");
    char *buffer;
    long size;
    if (file == NULL) return NULL;
    if (fseek(file, 0, SEEK_END) != 0 || (size = ftell(file)) < 0 || fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        return NULL;
    }
    buffer = malloc((size_t)size + 1u);
    if (buffer == NULL) { fclose(file); return NULL; }
    if (fread(buffer, 1, (size_t)size, file) != (size_t)size) { free(buffer); fclose(file); return NULL; }
    buffer[size] = '\0';
    fclose(file);
    *length = (size_t)size;
    return buffer;
}

static bool parse_decision(const char *text, YogDecision *out)
{
    if (strcmp(text, "ALLOW") == 0) { *out = YOG_ALLOW; return true; }
    if (strcmp(text, "DENY") == 0) { *out = YOG_DENY; return true; }
    if (strcmp(text, "REQUIRE_APPROVAL") == 0) { *out = YOG_REQUIRE_APPROVAL; return true; }
    return false;
}

/* Parses the TSV in place (the buffer outlives the requests). Returns the count or 0 on error. */
static size_t parse_requests(char *text, Request **out)
{
    size_t capacity = 64, count = 0;
    Request *list = malloc(capacity * sizeof(*list));
    char *line = text;
    if (list == NULL) return 0;
    while (line != NULL && *line != '\0') {
        char *end = strchr(line, '\n');
        char *fields[5];
        int n = 0;
        char *cursor = line;
        if (end != NULL) *end = '\0';
        if (end != NULL && end > line && end[-1] == '\r') end[-1] = '\0';
        if (*line != '\0') {
            while (n < 5) {
                char *tab = strchr(cursor, '\t');
                fields[n++] = cursor;
                if (tab == NULL) break;
                *tab = '\0';
                cursor = tab + 1;
            }
            if (n != 5) { fprintf(stderr, "FAIL: request line %zu has %d fields, expected 5\n", count + 1, n); free(list); return 0; }
            if (count == capacity) {
                Request *grown;
                capacity *= 2;
                grown = realloc(list, capacity * sizeof(*list));
                if (grown == NULL) { free(list); return 0; }
                list = grown;
            }
            list[count].label = fields[0];
            list[count].actor = fields[1];
            list[count].action = fields[2];
            list[count].resource = fields[3];
            if (!parse_decision(fields[4], &list[count].expected)) {
                fprintf(stderr, "FAIL: request line %zu has unknown expected decision '%s'\n", count + 1, fields[4]);
                free(list);
                return 0;
            }
            count++;
        }
        line = end != NULL ? end + 1 : NULL;
    }
    *out = list;
    return count;
}

static int parse_cpus(const char *text, int *cpus, int max)
{
    int count = 0;
    const char *p = text;
    while (*p != '\0') {
        char *end;
        long v = strtol(p, &end, 10);
        if (end == p || v < 0 || v >= CPU_SETSIZE || count == max) return -1;
        cpus[count++] = (int)v;
        p = end;
        if (*p == ',') p++;
        else if (*p != '\0') return -1;
    }
    return count;
}

static long peak_rss_kb(void)
{
    FILE *status = fopen("/proc/self/status", "r");
    char line[256];
    long value = -1;
    if (status == NULL) return -1;
    while (fgets(line, sizeof(line), status) != NULL) {
        if (strncmp(line, "VmHWM:", 6) == 0) { value = strtol(line + 6, NULL, 10); break; }
    }
    fclose(status);
    return value;
}

static int usage(void)
{
    fprintf(stderr, "usage: bench_scale POLICY REQUESTS.tsv --threads N --cpus C0,C1,... "
                    "[--duration S] [--warmup S] [--sample-every K]\n");
    return 2;
}

int main(int argc, char **argv)
{
    const char *policy_path, *requests_path, *cpu_text = NULL;
    int threads = 0, cpus[MAX_THREADS], cpu_count, i, status = 0;
    double duration = 10.0, warmup = 2.0;
    unsigned sample_every = 16;
    char *source, *request_text;
    size_t source_length, request_length, request_count;
    Request *requests = NULL;
    Yog *yog;
    YogError error;
    uint64_t compile_t0, compile_ns, ops = 0, errors = 0, mismatches = 0, samples = 0, max_ns = 0;
    uint64_t min_thread_ops = UINT64_MAX, max_thread_ops = 0;
    static uint64_t hist[HIST_BUCKETS];
    Worker *workers;
    pthread_t tids[MAX_THREADS];
    pthread_barrier_t barrier;
    int pin_errors = 0;

    if (argc < 3) return usage();
    policy_path = argv[1];
    requests_path = argv[2];
    for (i = 3; i < argc; ++i) {
        if (strcmp(argv[i], "--threads") == 0 && i + 1 < argc) threads = atoi(argv[++i]);
        else if (strcmp(argv[i], "--cpus") == 0 && i + 1 < argc) cpu_text = argv[++i];
        else if (strcmp(argv[i], "--duration") == 0 && i + 1 < argc) duration = atof(argv[++i]);
        else if (strcmp(argv[i], "--warmup") == 0 && i + 1 < argc) warmup = atof(argv[++i]);
        else if (strcmp(argv[i], "--sample-every") == 0 && i + 1 < argc) sample_every = (unsigned)atoi(argv[++i]);
        else return usage();
    }
    if (threads < 1 || threads > MAX_THREADS || cpu_text == NULL || duration <= 0.0 || warmup < 0.0 || sample_every < 1u)
        return usage();
    cpu_count = parse_cpus(cpu_text, cpus, MAX_THREADS);
    if (cpu_count != threads) {
        fprintf(stderr, "FAIL: --cpus lists %d CPUs but --threads is %d\n", cpu_count, threads);
        return 2;
    }

    source = read_file(policy_path, &source_length);
    request_text = read_file(requests_path, &request_length);
    if (source == NULL || request_text == NULL) { fprintf(stderr, "FAIL: cannot read inputs\n"); return 2; }
    request_count = parse_requests(request_text, &requests);
    if (request_count == 0) { fprintf(stderr, "FAIL: no requests parsed\n"); return 2; }

    compile_t0 = now_ns();
    yog = yog_compile(source, source_length, &error);
    compile_ns = now_ns() - compile_t0;
    if (yog == NULL) { fprintf(stderr, "FAIL: compile error at line %d: %s\n", error.line, error.message); return 2; }
    yog_set_limits(yog, yog_get_limits(yog)); /* limits fixed before any thread starts */

    workers = calloc((size_t)threads, sizeof(*workers));
    if (workers == NULL || pthread_barrier_init(&barrier, NULL, (unsigned)threads) != 0) {
        fprintf(stderr, "FAIL: allocation/barrier error\n");
        return 2;
    }
    {
        /* All workers share one schedule: warm-up starts now, measurement ends warmup+duration later. */
        uint64_t start = now_ns() + 50000000u; /* +50 ms so thread creation is not inside warm-up */
        for (i = 0; i < threads; ++i) {
            workers[i].index = i;
            workers[i].cpu = cpus[i];
            workers[i].yog = yog;
            workers[i].requests = requests;
            workers[i].request_count = request_count;
            workers[i].warm_end_ns = start + (uint64_t)(warmup * 1e9);
            workers[i].end_ns = workers[i].warm_end_ns + (uint64_t)(duration * 1e9);
            workers[i].sample_every = sample_every;
            workers[i].barrier = &barrier;
            if (pthread_create(&tids[i], NULL, worker_main, &workers[i]) != 0) {
                fprintf(stderr, "FAIL: pthread_create failed for thread %d\n", i);
                return 2;
            }
        }
    }
    for (i = 0; i < threads; ++i) pthread_join(tids[i], NULL);

    for (i = 0; i < threads; ++i) {
        size_t b;
        ops += workers[i].ops;
        errors += workers[i].errors;
        mismatches += workers[i].mismatches;
        samples += workers[i].samples;
        if (workers[i].max_ns > max_ns) max_ns = workers[i].max_ns;
        if (workers[i].ops < min_thread_ops) min_thread_ops = workers[i].ops;
        if (workers[i].ops > max_thread_ops) max_thread_ops = workers[i].ops;
        if (workers[i].pin_error != 0) pin_errors++;
        for (b = 0; b < HIST_BUCKETS; ++b) hist[b] += workers[i].hist[b];
    }

    printf("{\"tool\":\"bench_scale\",\"yog_version\":\"%s\",\"threads\":%d,\"cpus\":\"%s\","
           "\"duration_s\":%.3f,\"warmup_s\":%.3f,\"sample_every\":%u,\"requests\":%zu,"
           "\"policy_bytes\":%zu,\"compile_ms\":%.3f,\"ops\":%llu,\"ops_per_s\":%.1f,"
           "\"thread_ops_min\":%llu,\"thread_ops_max\":%llu,"
           "\"latency_ns\":{\"samples\":%llu,\"p50\":%.0f,\"p90\":%.0f,\"p99\":%.0f,\"p999\":%.0f,\"max\":%llu},"
           "\"errors\":%llu,\"mismatches\":%llu,\"pin_errors\":%d,\"peak_rss_kb\":%ld}\n",
           yog_version(), threads, cpu_text, duration, warmup, sample_every, request_count,
           source_length, (double)compile_ns / 1e6, (unsigned long long)ops, (double)ops / duration,
           (unsigned long long)min_thread_ops, (unsigned long long)max_thread_ops,
           (unsigned long long)samples, percentile(hist, samples, 0.50), percentile(hist, samples, 0.90),
           percentile(hist, samples, 0.99), percentile(hist, samples, 0.999), (unsigned long long)max_ns,
           (unsigned long long)errors, (unsigned long long)mismatches, pin_errors, peak_rss_kb());

    if (errors != 0 || mismatches != 0 || pin_errors != 0 || ops == 0) {
        fprintf(stderr, "FAIL: errors=%llu mismatches=%llu pin_errors=%d ops=%llu\n",
                (unsigned long long)errors, (unsigned long long)mismatches, pin_errors, (unsigned long long)ops);
        status = 1;
    }
    pthread_barrier_destroy(&barrier);
    yog_free(yog);
    free(workers);
    free(requests);
    free(request_text);
    free(source);
    return status;
}
