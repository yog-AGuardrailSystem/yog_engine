// Command loadgen is the closed-loop HTTP client for the A3-2 service sweep (issue #53).
//
//	loadgen -url http://127.0.0.1:18787/v1/check -requests workload.tsv \
//	        -workers N -warmup 3s -duration 20s
//
// Each worker owns one keep-alive connection and sends the next request as soon as the
// previous reply arrives (closed loop), cycling through the workload from a staggered
// start.  Every reply's "decision" is compared with the expected decision, so a broken
// server cannot pass as a fast one.  Latency is recorded for every request inside the
// measured window (after warm-up).
//
// requests TSV: label, actor, action, resource, expected (same file as bench_scale).
// Output: one JSON object on stdout.  Exit status 1 on any transport error, non-200
// reply or decision mismatch; 2 on usage errors.
package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"sort"
	"strings"
	"sync"
	"time"
)

type request struct {
	body     []byte
	expected string
}

type workerResult struct {
	latencies  []time.Duration // measured window only
	errors     int             // transport errors and non-200 replies
	mismatches int
	warmOps    int
	firstError string
}

func loadRequests(path string) ([]request, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	var out []request
	scanner := bufio.NewScanner(f)
	for line := 1; scanner.Scan(); line++ {
		text := strings.TrimRight(scanner.Text(), "\r")
		if text == "" {
			continue
		}
		fields := strings.Split(text, "\t")
		if len(fields) != 5 {
			return nil, fmt.Errorf("line %d: %d fields, want 5", line, len(fields))
		}
		body, _ := json.Marshal(map[string]string{"actor": fields[1], "action": fields[2], "resource": fields[3]})
		out = append(out, request{body: body, expected: fields[4]})
	}
	return out, scanner.Err()
}

func runWorker(id int, url string, reqs []request, keepAlive bool, warmEnd, end time.Time, res *workerResult, wg *sync.WaitGroup) {
	defer wg.Done()
	// keepAlive: one persistent connection per worker (a dedicated transport with a single
	// idle connection).  Otherwise every request opens and closes its own connection.
	client := &http.Client{
		Timeout: 30 * time.Second,
		Transport: &http.Transport{MaxIdleConnsPerHost: 1, MaxConnsPerHost: 1, DisableCompression: true,
			DisableKeepAlives: !keepAlive},
	}
	var reply struct {
		Decision string `json:"decision"`
	}
	next := (id * 7) % len(reqs)
	for {
		now := time.Now()
		if !now.Before(end) {
			return
		}
		measuring := !now.Before(warmEnd)
		r := reqs[next]
		next = (next + 1) % len(reqs)

		start := time.Now()
		resp, err := client.Post(url, "application/json", bytes.NewReader(r.body))
		var ok bool
		if err == nil {
			data, readErr := io.ReadAll(resp.Body)
			resp.Body.Close()
			elapsed := time.Since(start)
			switch {
			case readErr != nil:
				err = readErr
			case resp.StatusCode != http.StatusOK:
				err = fmt.Errorf("HTTP %d: %.200s", resp.StatusCode, data)
			default:
				reply.Decision = ""
				if jsonErr := json.Unmarshal(data, &reply); jsonErr != nil {
					err = jsonErr
				} else if reply.Decision != r.expected {
					res.mismatches++
					if res.firstError == "" {
						res.firstError = fmt.Sprintf("mismatch: got %s want %s for %s", reply.Decision, r.expected, r.body)
					}
				} else {
					ok = true
				}
			}
			if ok && measuring {
				res.latencies = append(res.latencies, elapsed)
			} else if ok {
				res.warmOps++
			}
		}
		if err != nil {
			res.errors++
			if res.firstError == "" {
				res.firstError = err.Error()
			}
		}
	}
}

func pct(sorted []time.Duration, q float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	i := int(q * float64(len(sorted)))
	if i >= len(sorted) {
		i = len(sorted) - 1
	}
	return float64(sorted[i].Nanoseconds())
}

func main() {
	url := flag.String("url", "", "check endpoint, e.g. http://127.0.0.1:18787/v1/check")
	path := flag.String("requests", "", "workload TSV")
	workers := flag.Int("workers", 1, "concurrent closed-loop workers (one connection each)")
	warmup := flag.Duration("warmup", 3*time.Second, "warm-up before measuring")
	duration := flag.Duration("duration", 20*time.Second, "measured window")
	keepAlive := flag.Bool("keepalive", true, "reuse one connection per worker (false: new connection per request)")
	flag.Parse()
	if *url == "" || *path == "" || *workers < 1 {
		flag.Usage()
		os.Exit(2)
	}
	reqs, err := loadRequests(*path)
	if err != nil || len(reqs) == 0 {
		fmt.Fprintf(os.Stderr, "FAIL: cannot load requests: %v\n", err)
		os.Exit(2)
	}

	warmEnd := time.Now().Add(*warmup)
	end := warmEnd.Add(*duration)
	results := make([]workerResult, *workers)
	var wg sync.WaitGroup
	for i := 0; i < *workers; i++ {
		wg.Add(1)
		go runWorker(i, *url, reqs, *keepAlive, warmEnd, end, &results[i], &wg)
	}
	wg.Wait()

	var all []time.Duration
	errorsTotal, mismatches := 0, 0
	firstError := ""
	for _, r := range results {
		all = append(all, r.latencies...)
		errorsTotal += r.errors
		mismatches += r.mismatches
		if firstError == "" {
			firstError = r.firstError
		}
	}
	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })
	var sum float64
	for _, d := range all {
		sum += float64(d.Nanoseconds())
	}
	mean := 0.0
	if len(all) > 0 {
		mean = sum / float64(len(all))
	}
	out := map[string]any{
		"tool": "loadgen", "workers": *workers, "keepalive": *keepAlive, "requests": len(reqs),
		"warmup_s": warmup.Seconds(), "duration_s": duration.Seconds(),
		"ops": len(all), "ops_per_s": float64(len(all)) / duration.Seconds(),
		"latency_ns": map[string]float64{
			"mean": mean, "p50": pct(all, 0.50), "p90": pct(all, 0.90),
			"p99": pct(all, 0.99), "p999": pct(all, 0.999), "max": pct(all, 1.0),
		},
		"errors": errorsTotal, "mismatches": mismatches, "first_error": firstError,
	}
	enc, _ := json.Marshal(out)
	fmt.Println(string(enc))
	if errorsTotal != 0 || mismatches != 0 || len(all) == 0 {
		fmt.Fprintf(os.Stderr, "FAIL: errors=%d mismatches=%d ops=%d first=%s\n", errorsTotal, mismatches, len(all), firstError)
		os.Exit(1)
	}
}
