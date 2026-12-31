package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/url"
	"os"
	"regexp"
	"strings"
)

var serverName = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{0,31}$`)

type Identity struct {
	TokenSHA256 string   `json:"token_sha256,omitempty"`
	ActorID     string   `json:"actor_id"`
	TenantID    string   `json:"tenant_id,omitempty"`
	User        string   `json:"user,omitempty"`
	Scopes      []string `json:"scopes,omitempty"`
}

type Upstream struct {
	Name    string            `json:"name"`
	Command []string          `json:"command,omitempty"`
	URL     string            `json:"url,omitempty"`
	Env     map[string]string `json:"env,omitempty"`     // value is "env:NAME" or "file:PATH"
	Headers map[string]string `json:"headers,omitempty"` // same; a "Bearer " prefix is allowed
}

type Config struct {
	Authz struct {
		URL      string `json:"url"`
		TokenEnv string `json:"token_env"`
	} `json:"authz"`
	Stdio     Identity   `json:"stdio_identity"`
	HTTPUsers []Identity `json:"http_identities,omitempty"`
	Upstreams []Upstream `json:"upstreams"`
}

func loopback(host string) bool {
	ip := net.ParseIP(host)
	return host == "localhost" || (ip != nil && ip.IsLoopback())
}

func LoadConfig(path string) (*Config, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	dec := json.NewDecoder(f)
	dec.DisallowUnknownFields()
	var c Config
	if err := dec.Decode(&c); err != nil {
		return nil, fmt.Errorf("config: %w", err)
	}
	u, err := url.Parse(c.Authz.URL)
	if err != nil || u.Scheme != "http" || !loopback(u.Hostname()) {
		return nil, errors.New("config: authz.url must be http on a loopback address")
	}
	if len(c.Upstreams) == 0 {
		return nil, errors.New("config: at least one upstream is required")
	}
	seen := map[string]bool{}
	for _, up := range c.Upstreams {
		if !serverName.MatchString(up.Name) || seen[up.Name] {
			return nil, fmt.Errorf("config: bad or duplicate upstream name %q", up.Name)
		}
		seen[up.Name] = true
		if (len(up.Command) == 0) == (up.URL == "") {
			return nil, fmt.Errorf("config: upstream %s needs exactly one of command or url", up.Name)
		}
	}
	actors := map[string]bool{}
	for _, id := range c.HTTPUsers {
		if id.ActorID == "" || len(id.TokenSHA256) != 64 || actors[id.ActorID] {
			return nil, errors.New("config: each http identity needs a unique actor_id and a sha256 token hash")
		}
		actors[id.ActorID] = true
	}
	return &c, nil
}

// resolveSecret turns a reference into a value.  Literal secrets in the config are refused.
func resolveSecret(ref string) (string, error) {
	prefix := ""
	if rest, ok := strings.CutPrefix(ref, "Bearer "); ok {
		prefix, ref = "Bearer ", rest
	}
	var value string
	if name, ok := strings.CutPrefix(ref, "env:"); ok {
		value = os.Getenv(name)
	} else if file, ok := strings.CutPrefix(ref, "file:"); ok {
		data, err := os.ReadFile(file)
		if err != nil {
			return "", errors.New("cannot read a secret file")
		}
		value = strings.TrimSpace(string(data))
	} else {
		return "", errors.New("secrets must be env:NAME or file:PATH references")
	}
	if len(value) < 8 {
		return "", errors.New("a referenced secret is missing or shorter than 8 characters")
	}
	return prefix + value, nil
}
