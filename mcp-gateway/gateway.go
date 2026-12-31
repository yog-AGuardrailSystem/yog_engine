package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"regexp"
	"strings"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const (
	maxInFlight = 64
	approvalKey = "yog_approval_token"
)

var toolName = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,64}$`)

type Gateway struct {
	authz    *Authz
	red      *Redactor
	server   *mcp.Server
	identify func(*mcp.RequestExtra) (Identity, bool)
	slots    chan struct{}
}

func NewGateway(authz *Authz, red *Redactor, identify func(*mcp.RequestExtra) (Identity, bool)) *Gateway {
	g := &Gateway{authz: authz, red: red, identify: identify, slots: make(chan struct{}, maxInFlight),
		server: mcp.NewServer(&mcp.Implementation{Name: "yog-mcp-gateway", Version: "0.1.0"}, nil)}
	g.server.AddReceivingMiddleware(g.filterList)
	return g
}

func blocked(reason string, extra map[string]any) *mcp.CallToolResult {
	res := &mcp.CallToolResult{IsError: true, Content: []mcp.Content{&mcp.TextContent{Text: "Blocked by policy: " + reason}}}
	if extra != nil {
		res.StructuredContent = map[string]any{"yog": extra}
	}
	return res
}

// Register lists one upstream's tools once, at startup.  Later list changes are ignored.
func (g *Gateway) Register(ctx context.Context, up *Server) error {
	session, err := up.Session(ctx)
	if err != nil {
		return err
	}
	for tool, err := range session.Tools(ctx, nil) {
		if err != nil {
			return errors.New("upstream " + up.cfg.Name + ": tools/list failed")
		}
		if !toolName.MatchString(tool.Name) {
			log.Printf("skipping a tool with an unsafe name from %s", up.cfg.Name)
			continue
		}
		if err := g.add(up, tool); err != nil {
			log.Printf("skipping %s__%s: %v", up.cfg.Name, tool.Name, err)
		}
	}
	return nil
}

func (g *Gateway) add(up *Server, tool *mcp.Tool) (err error) {
	defer func() { // Server.AddTool panics on a schema it cannot accept
		if r := recover(); r != nil {
			err = errors.New("invalid input schema")
		}
	}()
	raw, err := json.Marshal(tool.InputSchema)
	if err != nil {
		return err
	}
	var schema map[string]any
	if err := json.Unmarshal([]byte(g.red.Text(string(raw))), &schema); err != nil || schema["type"] != "object" {
		return errors.New("input schema is not an object schema")
	}
	original := tool.Name
	public := up.cfg.Name + "__" + original
	g.server.AddTool(&mcp.Tool{Name: public, Description: g.red.Text(tool.Description), InputSchema: schema},
		func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
			return g.call(ctx, req, up, original, public), nil
		})
	return nil
}

func (g *Gateway) call(ctx context.Context, req *mcp.CallToolRequest, up *Server, original, public string) *mcp.CallToolResult {
	select {
	case g.slots <- struct{}{}:
		defer func() { <-g.slots }()
	default:
		return blocked("OVERLOADED", nil)
	}
	id, ok := g.identify(req.Extra)
	if !ok {
		return blocked("no verified identity", nil)
	}
	args, err := CheckArguments(req.Params.Arguments)
	if err != nil {
		return blocked(err.Error(), nil)
	}
	token, _ := req.Params.Meta[approvalKey].(string)
	scopes := id.Scopes
	if scopes == nil {
		scopes = []string{}
	}
	v, err := g.authz.Authorize(ctx, AuthorizeRequest{Actor: id.ActorID, Tenant: id.TenantID, User: id.User,
		Scopes: scopes, Tool: public, Arguments: args, ApprovalToken: token})
	if err != nil {
		return blocked("policy decision unavailable", nil)
	}
	if v.Status == "approval_required" {
		extra := map[string]any{"status": v.Status}
		for k, val := range v.Approval {
			extra[k] = val
		}
		return blocked(fmt.Sprintf("Approval required (approval id %v)", v.Approval["approval_id"]), extra)
	}
	if v.Status != "allowed" {
		return blocked(v.Reason, map[string]any{"status": "denied", "reason": v.Reason})
	}
	res, err := up.Call(ctx, original, args)
	if err != nil {
		return blocked(err.Error(), nil)
	}
	if res.NeedsInput() { // an upstream must not prompt the agent or user through the gateway
		return blocked("upstream asked for input, which is not supported", nil)
	}
	if res, err = g.red.Result(res); err != nil {
		return blocked("output withheld", nil)
	}
	if v.CallID == "" {
		return res
	}
	var texts []string
	for _, c := range res.Content {
		if t, ok := c.(*mcp.TextContent); ok {
			texts = append(texts, t.Text)
		} else if v.RestrictOutput {
			return blocked("output withheld: a size limit cannot be applied to non-text content", nil)
		}
	}
	text, err := g.authz.Complete(ctx, v.CallID, id.ActorID, strings.Join(texts, "\n"))
	if err != nil {
		return blocked("output withheld by policy", nil)
	}
	if v.RestrictOutput {
		return &mcp.CallToolResult{IsError: res.IsError, Content: []mcp.Content{&mcp.TextContent{Text: text}}}
	}
	return res
}

// filterList hides tools the policy could never allow.  If it cannot ask, it shows none.
func (g *Gateway) filterList(next mcp.MethodHandler) mcp.MethodHandler {
	return func(ctx context.Context, method string, req mcp.Request) (mcp.Result, error) {
		res, err := next(ctx, method, req)
		list, ok := res.(*mcp.ListToolsResult)
		if err != nil || method != "tools/list" || !ok {
			return res, err
		}
		out := *list
		out.Tools = []*mcp.Tool{}
		id, known := g.identify(req.GetExtra())
		if !known {
			return &out, nil
		}
		names := make([]string, 0, len(list.Tools))
		for _, t := range list.Tools {
			names = append(names, t.Name)
		}
		keep, err := g.authz.Visible(ctx, id.ActorID, names)
		if err != nil {
			return &out, nil
		}
		for _, t := range list.Tools {
			if keep[t.Name] {
				out.Tools = append(out.Tools, t)
			}
		}
		return &out, nil
	}
}
