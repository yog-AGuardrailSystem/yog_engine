// Command yog-mcp-gateway puts YOG policy between agents and MCP servers.
package main

import (
	"context"
	"crypto/sha256"
	"crypto/subtle"
	"crypto/tls"
	"encoding/hex"
	"errors"
	"flag"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"sync"
	"time"

	"github.com/modelcontextprotocol/go-sdk/auth"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const (
	maxConnections = 256
	maxSessions    = 128
)

type limitListener struct {
	net.Listener
	slots chan struct{}
}

type limitConn struct {
	net.Conn
	once    sync.Once
	release func()
}

func (c *limitConn) Close() error {
	err := c.Conn.Close()
	c.once.Do(c.release)
	return err
}

func (l limitListener) Accept() (net.Conn, error) {
	for {
		conn, err := l.Listener.Accept()
		if err != nil {
			return nil, err
		}
		select {
		case l.slots <- struct{}{}:
			return &limitConn{Conn: conn, release: func() { <-l.slots }}, nil
		default:
			conn.Close()
		}
	}
}

func httpHandler(cfg *Config, g *Gateway) http.Handler {
	verify := func(_ context.Context, token string, _ *http.Request) (*auth.TokenInfo, error) {
		sum := sha256.Sum256([]byte(token))
		got := []byte(hex.EncodeToString(sum[:]))
		for _, id := range cfg.HTTPUsers {
			if subtle.ConstantTimeCompare(got, []byte(id.TokenSHA256)) == 1 {
				// UserID binds a session to its owner; the SDK refuses it for anyone else.
				return &auth.TokenInfo{UserID: id.ActorID, Expiration: time.Now().Add(time.Hour)}, nil
			}
		}
		return nil, auth.ErrInvalidToken
	}
	mcpHandler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return g.server },
		&mcp.StreamableHTTPOptions{
			SessionTimeout:        15 * time.Minute,
			MaxRequestBodyBytes:   1 << 20,
			CrossOriginProtection: http.NewCrossOriginProtection(),
		})
	capped := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Mcp-Session-Id") == "" {
			open := 0
			for range g.server.Sessions() {
				open++
			}
			if open >= maxSessions {
				http.Error(w, "too many sessions", http.StatusServiceUnavailable)
				return
			}
		}
		mcpHandler.ServeHTTP(w, r)
	})
	mux := http.NewServeMux()
	mux.Handle("/mcp", auth.RequireBearerToken(verify, nil)(capped))
	return mux
}

func run() error {
	configPath := flag.String("config", "", "gateway JSON config")
	transport := flag.String("transport", "stdio", "stdio or http")
	listen := flag.String("listen", "127.0.0.1:8800", "HTTP listen address")
	cert := flag.String("tls-cert", "", "TLS certificate")
	key := flag.String("tls-key", "", "TLS private key")
	flag.Parse()

	cfg, err := LoadConfig(*configPath)
	if err != nil {
		return err
	}
	token := os.Getenv(cfg.Authz.TokenEnv)
	if len(token) < 32 {
		return errors.New("the authz token variable is empty or shorter than 32 characters")
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	red := &Redactor{}
	red.Add(token)
	authz := NewAuthz(cfg.Authz.URL, token)
	if err := authz.Healthy(ctx); err != nil {
		return err
	}

	var identify func(*mcp.RequestExtra) (Identity, bool)
	switch *transport {
	case "stdio":
		if cfg.Stdio.ActorID == "" {
			return errors.New("config: stdio_identity.actor_id is required for stdio")
		}
		identify = func(*mcp.RequestExtra) (Identity, bool) { return cfg.Stdio, true }
	case "http":
		if len(cfg.HTTPUsers) == 0 {
			return errors.New("config: http_identities is required for http")
		}
		identify = func(extra *mcp.RequestExtra) (Identity, bool) {
			if extra == nil || extra.TokenInfo == nil {
				return Identity{}, false
			}
			for _, id := range cfg.HTTPUsers {
				if id.ActorID == extra.TokenInfo.UserID {
					return id, true
				}
			}
			return Identity{}, false
		}
	default:
		return errors.New("--transport must be stdio or http")
	}

	g := NewGateway(authz, red, identify)
	for _, u := range cfg.Upstreams {
		up, err := NewUpstream(u, red)
		if err != nil {
			return err
		}
		if err := g.Register(ctx, up); err != nil {
			return err
		}
	}
	if *transport == "stdio" {
		return g.server.Run(ctx, &mcp.StdioTransport{})
	}

	host, _, err := net.SplitHostPort(*listen)
	if err != nil {
		return err
	}
	useTLS := *cert != "" && *key != ""
	if !useTLS && !loopback(host) {
		return errors.New("refusing a non-loopback address without TLS")
	}
	listener, err := net.Listen("tcp", *listen)
	if err != nil {
		return err
	}
	server := &http.Server{Handler: httpHandler(cfg, g), ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout: 60 * time.Second, MaxHeaderBytes: 64 << 10, TLSConfig: &tls.Config{MinVersion: tls.VersionTLS12}}
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		_ = server.Shutdown(shutdown)
	}()
	limited := limitListener{listener, make(chan struct{}, maxConnections)}
	log.Printf("listening on %s/mcp", listener.Addr())
	if useTLS {
		err = server.ServeTLS(limited, *cert, *key)
	} else {
		err = server.Serve(limited)
	}
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}

func main() {
	log.SetOutput(os.Stderr) // stdout belongs to the MCP stdio transport
	if err := run(); err != nil {
		log.Fatal(err)
	}
}
