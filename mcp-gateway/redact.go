package main

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const redacted = "[REDACTED]"

var errWithheld = errors.New("output withheld: it contained a credential")

type Redactor struct{ needles []string }

// Add registers a secret in every textual form it could take inside a JSON document.
func (r *Redactor) Add(secret string) {
	secret = strings.TrimPrefix(secret, "Bearer ")
	quoted, _ := json.Marshal(secret)
	r.needles = append(r.needles, secret, string(quoted[1:len(quoted)-1]),
		base64.StdEncoding.EncodeToString([]byte(secret)), base64.RawURLEncoding.EncodeToString([]byte(secret)))
}

func (r *Redactor) Text(s string) string {
	for _, n := range r.needles {
		s = strings.ReplaceAll(s, n, redacted)
	}
	return s
}

func (r *Redactor) contains(b []byte) bool {
	for _, n := range r.needles {
		if bytes.Contains(b, []byte(n)) {
			return true
		}
	}
	return false
}

// Result scrubs a tool result.  Binary content holding a secret withholds the whole result.
func (r *Redactor) Result(in *mcp.CallToolResult) (*mcp.CallToolResult, error) {
	for _, c := range in.Content {
		var blob []byte
		switch v := c.(type) {
		case *mcp.ImageContent:
			blob = v.Data
		case *mcp.AudioContent:
			blob = v.Data
		case *mcp.EmbeddedResource:
			if v.Resource != nil {
				blob = v.Resource.Blob
			}
		}
		if r.contains(blob) {
			return nil, errWithheld
		}
	}
	raw, err := json.Marshal(in)
	if err != nil {
		return nil, err
	}
	out := new(mcp.CallToolResult)
	if err := json.Unmarshal([]byte(r.Text(string(raw))), out); err != nil {
		return nil, err
	}
	out.Meta = nil // upstream metadata is never needed by the agent
	return out, nil
}
