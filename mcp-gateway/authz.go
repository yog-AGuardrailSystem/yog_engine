package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"time"
)

type AuthorizeRequest struct {
	Actor         string          `json:"actor"`
	Tenant        string          `json:"tenant,omitempty"`
	User          string          `json:"user,omitempty"`
	Scopes        []string        `json:"scopes"`
	Tool          string          `json:"tool"`
	Arguments     json.RawMessage `json:"arguments"`
	ApprovalToken string          `json:"approval_token,omitempty"`
}

type Verdict struct {
	Status         string         `json:"status"`
	Reason         string         `json:"reason"`
	CallID         string         `json:"call_id"`
	RestrictOutput bool           `json:"restrict_output"`
	Approval       map[string]any `json:"approval"`
}

type Authz struct {
	base, token string
	client      *http.Client
}

func NewAuthz(base, token string) *Authz {
	return &Authz{base: base, token: token, client: &http.Client{
		Timeout:       8 * time.Second, // above the engine's 5 s deadline
		Transport:     &http.Transport{Proxy: nil, MaxIdleConnsPerHost: 32},
		CheckRedirect: func(*http.Request, []*http.Request) error { return errors.New("redirect refused") },
	}}
}

// post returns an error for anything but a well-formed 200, and every caller treats an error as DENY.
func (a *Authz) post(ctx context.Context, method, path string, in, out any) error {
	var body io.Reader
	if in != nil {
		data, err := json.Marshal(in)
		if err != nil {
			return err
		}
		body = bytes.NewReader(data)
	}
	req, err := http.NewRequestWithContext(ctx, method, a.base+path, body)
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+a.token)
	req.Header.Set("Content-Type", "application/json")
	res, err := a.client.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return errors.New("authorization service refused the request")
	}
	return json.NewDecoder(io.LimitReader(res.Body, 9<<20)).Decode(out)
}

func (a *Authz) Healthy(ctx context.Context) error {
	var out struct {
		OK bool `json:"ok"`
	}
	if err := a.post(ctx, http.MethodGet, "/healthz", nil, &out); err != nil || !out.OK {
		return errors.New("authorization service is not healthy")
	}
	return nil
}

func (a *Authz) Authorize(ctx context.Context, r AuthorizeRequest) (v Verdict, err error) {
	err = a.post(ctx, http.MethodPost, "/v1/authorize", r, &v)
	return v, err
}

func (a *Authz) Complete(ctx context.Context, callID, actor, text string) (string, error) {
	var out struct {
		Status string `json:"status"`
		Text   string `json:"text"`
	}
	in := map[string]string{"call_id": callID, "actor": actor, "text": text}
	if err := a.post(ctx, http.MethodPost, "/v1/complete", in, &out); err != nil {
		return "", err
	}
	if out.Status != "allowed" {
		return "", errors.New("output withheld by policy")
	}
	return out.Text, nil
}

func (a *Authz) Visible(ctx context.Context, actor string, names []string) (map[string]bool, error) {
	var out struct {
		Tools []string `json:"tools"`
	}
	if err := a.post(ctx, http.MethodPost, "/v1/visible", map[string]any{"actor": actor, "tools": names}, &out); err != nil {
		return nil, err
	}
	keep := map[string]bool{}
	for _, n := range out.Tools {
		keep[n] = true
	}
	return keep, nil
}
