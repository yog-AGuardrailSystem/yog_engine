package main

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func TestCheckArguments(t *testing.T) {
	good := []string{``, `{}`, `{"a":{"b":[1,{"c":2}]}}`, `{"n":12345678901234567890}`}
	for _, s := range good {
		if _, err := CheckArguments(json.RawMessage(s)); err != nil {
			t.Errorf("%q refused: %v", s, err)
		}
	}
	bad := []string{`[]`, `"x"`, `null`, `{"a":1,"a":2}`, `{"a":1,"\u0061":2}`, `{"o":{"k":1,"k":2}}`, `{} {}`,
		`{"a":`, `{"a":` + strings.Repeat("[", 40) + strings.Repeat("]", 40) + `}`,
		`{"a":"` + strings.Repeat("x", maxArgumentBytes) + `"}`, "{\"a\":\"\xff\"}"}
	for _, s := range bad {
		if _, err := CheckArguments(json.RawMessage(s)); err == nil {
			t.Errorf("accepted %.40q", s)
		}
	}
}

func TestRedaction(t *testing.T) {
	r := &Redactor{}
	r.Add("Bearer s3cr<t>-value")
	out, err := r.Result(&mcp.CallToolResult{Content: []mcp.Content{&mcp.TextContent{Text: "key=s3cr<t>-value"}},
		StructuredContent: map[string]any{"token": "s3cr<t>-value"}})
	if err != nil {
		t.Fatal(err)
	}
	raw, _ := json.Marshal(out)
	if strings.Contains(string(raw), "s3cr") || !strings.Contains(string(raw), redacted) {
		t.Fatalf("leaked: %s", raw)
	}
	_, err = r.Result(&mcp.CallToolResult{Content: []mcp.Content{
		&mcp.ImageContent{Data: []byte("..s3cr<t>-value.."), MIMEType: "image/png"}}})
	if err == nil {
		t.Fatal("binary content with a secret was not withheld")
	}
}

func TestConfigRefusesLiteralSecretsAndRemoteAuthz(t *testing.T) {
	if _, err := resolveSecret("sk-literal-value-123"); err == nil {
		t.Fatal("literal secret accepted")
	}
	if loopback("10.0.0.5") || !loopback("127.0.0.1") || !loopback("::1") {
		t.Fatal("loopback detection is wrong")
	}
}
