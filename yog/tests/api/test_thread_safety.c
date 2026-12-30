/*
 * test_thread_safety.c -- thread-safety stress for the documented C ABI contract.
 *
 * Evaluator threads share one immutable Yog handle and call yog_check_json
 * concurrently.  Reload threads repeatedly compile, evaluate and free fresh
 * handles, modelling the platform's snapshot-and-free policy reload pattern.
 * The test is designed to run under ThreadSanitizer; worker threads only update
 * their own failure counters and the main thread reports all checks.
 */
#include "../test_util.h"

#include <stdio.h>
#include <string.h>

#include "api/yog.h"

#define EVAL_THREADS 8
#define EVAL_ITERATIONS 2000
#define RELOAD_THREADS 2
#define RELOAD_ITERATIONS 200

static const char POLICY[] =
    "version 2\n"
    "allow run_tool(A, R):\n"
    "    A == \"team-a\"\n"
    "    starts_with(R, \"ok-\")\n"
    "deny run_tool(A, R):\n"
    "    A == \"team-a\"\n"
    "    starts_with(R, \"no-\")\n";

/* Same rules with different layout/comment lines: a distinct but equivalent
 * source text for the reload threads. */
static const char POLICY_ALT[] =
    "version 2\n"
    "\n"
    "# equivalent policy used by concurrent reloads\n"
    "deny run_tool(A, R):\n"
    "    A == \"team-a\"\n"
    "    starts_with(R, \"no-\")\n"
    "allow run_tool(A, R):\n"
    "    A == \"team-a\"\n"
    "    starts_with(R, \"ok-\")\n";

static void check_resource(Yog *yog, const char *resource, YogDecision expected,
                           int *failures)
{
    char json[160];
    YogResult result = {0};
    YogError error;
    int n = snprintf(json, sizeof(json),
                     "{\"actor\":\"team-a\",\"action\":\"run_tool\",\"resource\":\"%s\"}",
                     resource);
    if (n < 0 || (size_t)n >= sizeof(json)) {
        (*failures)++;
        return;
    }
    if (!yog_check_json(yog, json, (size_t)n, false, &result, &error) ||
        result.decision != expected) {
        (*failures)++;
    }
    yog_result_free(&result);
}

typedef struct {
    Yog *shared;
    int  failures;
} EvalJob;

typedef struct {
    int failures;
} ReloadJob;

static void run_eval(EvalJob *job)
{
    int i;
    for (i = 0; i < EVAL_ITERATIONS; ++i) {
        if ((i & 1) == 0) {
            check_resource(job->shared, "ok-tool", YOG_ALLOW, &job->failures);
        } else {
            check_resource(job->shared, "no-tool", YOG_DENY, &job->failures);
        }
    }
}

static void run_reload(ReloadJob *job)
{
    int i;
    for (i = 0; i < RELOAD_ITERATIONS; ++i) {
        const char *text = (i & 1) == 0 ? POLICY_ALT : POLICY;
        YogError error;
        Yog *yog = yog_compile(text, strlen(text), &error);
        if (yog == NULL) {
            job->failures++;
            continue;
        }
        check_resource(yog, "ok-reload", YOG_ALLOW, &job->failures);
        check_resource(yog, "no-reload", YOG_DENY, &job->failures);
        check_resource(yog, "other-reload", YOG_DENY, &job->failures);
        yog_free(yog);
    }
}

#ifdef _WIN32
#include <windows.h>

static DWORD WINAPI eval_entry(LPVOID argument)
{
    run_eval((EvalJob *)argument);
    return 0;
}

static DWORD WINAPI reload_entry(LPVOID argument)
{
    run_reload((ReloadJob *)argument);
    return 0;
}

static void test_concurrent_checks_and_reloads(void)
{
    YogError error;
    Yog *shared = yog_compile(POLICY, strlen(POLICY), &error);
    EvalJob eval_jobs[EVAL_THREADS];
    ReloadJob reload_jobs[RELOAD_THREADS];
    HANDLE eval_handles[EVAL_THREADS];
    HANDLE reload_handles[RELOAD_THREADS];
    int i;

    TEST_CHECK(shared != NULL);
    if (shared == NULL) return;

    for (i = 0; i < EVAL_THREADS; ++i) {
        eval_jobs[i].shared = shared;
        eval_jobs[i].failures = 0;
        eval_handles[i] = CreateThread(NULL, 0, eval_entry, &eval_jobs[i], 0, NULL);
        TEST_CHECK(eval_handles[i] != NULL);
    }
    for (i = 0; i < RELOAD_THREADS; ++i) {
        reload_jobs[i].failures = 0;
        reload_handles[i] = CreateThread(NULL, 0, reload_entry, &reload_jobs[i], 0, NULL);
        TEST_CHECK(reload_handles[i] != NULL);
    }
    for (i = 0; i < EVAL_THREADS; ++i) {
        if (eval_handles[i] != NULL) {
            (void)WaitForSingleObject(eval_handles[i], INFINITE);
            (void)CloseHandle(eval_handles[i]);
        }
    }
    for (i = 0; i < RELOAD_THREADS; ++i) {
        if (reload_handles[i] != NULL) {
            (void)WaitForSingleObject(reload_handles[i], INFINITE);
            (void)CloseHandle(reload_handles[i]);
        }
    }
    for (i = 0; i < EVAL_THREADS; ++i) TEST_CHECK(eval_jobs[i].failures == 0);
    for (i = 0; i < RELOAD_THREADS; ++i) TEST_CHECK(reload_jobs[i].failures == 0);
    yog_free(shared);
}
#else
#include <pthread.h>

static void *eval_entry(void *argument)
{
    run_eval((EvalJob *)argument);
    return NULL;
}

static void *reload_entry(void *argument)
{
    run_reload((ReloadJob *)argument);
    return NULL;
}

static void test_concurrent_checks_and_reloads(void)
{
    YogError error;
    Yog *shared = yog_compile(POLICY, strlen(POLICY), &error);
    EvalJob eval_jobs[EVAL_THREADS];
    ReloadJob reload_jobs[RELOAD_THREADS];
    pthread_t eval_threads[EVAL_THREADS];
    pthread_t reload_threads[RELOAD_THREADS];
    int eval_created[EVAL_THREADS];
    int reload_created[RELOAD_THREADS];
    int i;

    TEST_CHECK(shared != NULL);
    if (shared == NULL) return;

    for (i = 0; i < EVAL_THREADS; ++i) {
        eval_jobs[i].shared = shared;
        eval_jobs[i].failures = 0;
        eval_created[i] = pthread_create(&eval_threads[i], NULL, eval_entry, &eval_jobs[i]) == 0;
        TEST_CHECK(eval_created[i]);
    }
    for (i = 0; i < RELOAD_THREADS; ++i) {
        reload_jobs[i].failures = 0;
        reload_created[i] = pthread_create(&reload_threads[i], NULL, reload_entry, &reload_jobs[i]) == 0;
        TEST_CHECK(reload_created[i]);
    }
    for (i = 0; i < EVAL_THREADS; ++i) {
        if (eval_created[i]) (void)pthread_join(eval_threads[i], NULL);
    }
    for (i = 0; i < RELOAD_THREADS; ++i) {
        if (reload_created[i]) (void)pthread_join(reload_threads[i], NULL);
    }
    for (i = 0; i < EVAL_THREADS; ++i) TEST_CHECK(eval_jobs[i].failures == 0);
    for (i = 0; i < RELOAD_THREADS; ++i) TEST_CHECK(reload_jobs[i].failures == 0);
    yog_free(shared);
}
#endif

int main(void)
{
    test_concurrent_checks_and_reloads();
    return test_report("test_thread_safety");
}
