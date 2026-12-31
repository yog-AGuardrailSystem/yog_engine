package main

import (
	"context"
	"errors"
	"io"
	"net/http"
	"os"
	"os/exec"
	"sync"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type headerTransport struct {
	headers map[string]string
	next    http.RoundTripper
}

func (h headerTransport) RoundTrip(r *http.Request) (*http.Response, error) {
	r = r.Clone(r.Context())
	for k, v := range h.headers {
		r.Header.Set(k, v)
	}
	return h.next.RoundTrip(r)
}

type Server struct {
	cfg     Upstream
	secrets map[string]string // resolved env or headers
	mu      sync.Mutex
	session *mcp.ClientSession
}

func NewUpstream(cfg Upstream, red *Redactor) (*Server, error) {
	refs := cfg.Env
	if cfg.URL != "" {
		refs = cfg.Headers
	}
	s := &Server{cfg: cfg, secrets: map[string]string{}}
	for k, ref := range refs {
		v, err := resolveSecret(ref)
		if err != nil {
			return nil, errors.New("upstream " + cfg.Name + ": " + err.Error())
		}
		s.secrets[k] = v
		red.Add(v)
	}
	return s, nil
}

func (s *Server) transport() mcp.Transport {
	if s.cfg.URL != "" {
		return &mcp.StreamableClientTransport{
			Endpoint:             s.cfg.URL,
			DisableStandaloneSSE: true,
			HTTPClient: &http.Client{
				Transport:     headerTransport{s.secrets, http.DefaultTransport},
				CheckRedirect: func(*http.Request, []*http.Request) error { return errors.New("redirect refused") },
			},
		}
	}
	cmd := exec.Command(s.cfg.Command[0], s.cfg.Command[1:]...)
	// Never inherit the gateway's environment: it holds other servers' secrets and the authz token.
	cmd.Env = []string{}
	for _, name := range []string{"PATH", "HOME", "TMPDIR", "TEMP", "TMP", "SystemRoot"} {
		if v, ok := os.LookupEnv(name); ok {
			cmd.Env = append(cmd.Env, name+"="+v)
		}
	}
	for k, v := range s.secrets {
		cmd.Env = append(cmd.Env, k+"="+v)
	}
	cmd.Stderr = io.Discard // upstream logs may echo credentials
	return &mcp.CommandTransport{Command: cmd}
}

func (s *Server) Session(ctx context.Context) (*mcp.ClientSession, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.session != nil {
		return s.session, nil
	}
	// An upstream is untrusted: advertise no roots, sampling or elicitation to it.
	client := mcp.NewClient(&mcp.Implementation{Name: "yog-mcp-gateway", Version: "0.1.0"},
		&mcp.ClientOptions{Capabilities: &mcp.ClientCapabilities{}})
	session, err := client.Connect(ctx, s.transport(), nil)
	if err != nil {
		return nil, errors.New("upstream " + s.cfg.Name + " is unavailable")
	}
	s.session = session
	return session, nil
}

// Drop discards a broken session; the next call reconnects.  The failed call is never retried.
func (s *Server) Drop(bad *mcp.ClientSession) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.session == bad {
		s.session = nil
		go bad.Close()
	}
}

func (s *Server) Call(ctx context.Context, tool string, args any) (*mcp.CallToolResult, error) {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()
	session, err := s.Session(ctx)
	if err != nil {
		return nil, err
	}
	res, err := session.CallTool(ctx, &mcp.CallToolParams{Name: tool, Arguments: args})
	if err != nil {
		s.Drop(session)
		return nil, errors.New("upstream call failed")
	}
	return res, nil
}
