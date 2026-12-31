package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"unicode/utf8"
)

const (
	maxArgumentBytes = 256 << 10
	maxArgumentDepth = 32
)

// CheckArguments accepts one JSON object without duplicate keys.  The same bytes are evaluated and
// forwarded, so two parsers must not be able to read them differently.
func CheckArguments(raw json.RawMessage) (json.RawMessage, error) {
	if len(raw) == 0 {
		return json.RawMessage(`{}`), nil
	}
	if len(raw) > maxArgumentBytes || !utf8.Valid(raw) {
		return nil, errors.New("arguments are too large or not UTF-8")
	}
	if t := bytes.TrimSpace(raw); len(t) == 0 || t[0] != '{' {
		return nil, errors.New("arguments must be a JSON object")
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	if err := walk(dec, 0); err != nil {
		return nil, err
	}
	if _, err := dec.Token(); err != io.EOF {
		return nil, errors.New("trailing data after arguments")
	}
	return raw, nil
}

func walk(dec *json.Decoder, depth int) error {
	tok, err := dec.Token()
	if err != nil {
		return errors.New("arguments are not valid JSON")
	}
	delim, ok := tok.(json.Delim)
	if !ok {
		return nil
	}
	if depth >= maxArgumentDepth {
		return errors.New("arguments are nested too deeply")
	}
	keys := map[string]bool{}
	for dec.More() {
		if delim == '{' {
			key, err := dec.Token()
			name, isText := key.(string)
			if err != nil || !isText || keys[name] {
				return errors.New("arguments have a duplicate or invalid key")
			}
			keys[name] = true
		}
		if err := walk(dec, depth+1); err != nil {
			return err
		}
	}
	_, err = dec.Token()
	return err
}
