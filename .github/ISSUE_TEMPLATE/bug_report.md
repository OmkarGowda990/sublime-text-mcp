---
name: Bug report
about: Report a problem with sublime-text-mcp
title: "[Bug]: "
labels: bug
assignees: ""
---

## Describe the bug

<!-- What happened? What did you expect the MCP server or bridge to do? -->

## Steps to reproduce

1.
2.
3.

## Expected behavior

<!-- What should have happened? -->

## Actual behavior

<!-- What happened instead? -->

## Environment

- OS:
- Sublime Text version/build:
- Docker version:
- Client + version:

## Bridge ping output

Paste the result of:

```bash
curl -s -X POST http://127.0.0.1:6124/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"sublime/ping","params":{}}'
```

```text

```

## Relevant logs

```text

```
