# AI integration stack for a self-hosted Python application: MCP, Python MCP tooling, local and hosted model gateway (state as of 2026-12-08)

Reading notes for the report writer:
- All facts were read from the cited page on 2026-12-08. Version numbers move weekly in this field; three of the packages below (litellm 1.113.0, pgvector 1.0.0, pydantic-ai 2.80.0) published a release within hours of this research, so "latest" figures may already be stale.
- "UNVERIFIED" marks items that could not be confirmed on a primary source in this session. They are listed under Gaps, never under Cited Findings, unless the bullet says so explicitly.
- The MCP specification changed fundamentally on 2026-07-28. Material written before August 2026 (including most tutorials) describes the older handshake-and-session protocol.

## 1. MCP specification: current revision, what 2025 and 2026 changed, transports, authorization, primitives

### Takeaway
The current revision is `2026-07-28`, and it is a break with the past: MCP is now stateless (no `initialize` handshake, no sessions, no server-initiated requests), with every request carrying its own version and capabilities. Transports are stdio and Streamable HTTP (POST only); the old HTTP+SSE transport is formally Deprecated, and authorization for HTTP servers is OAuth 2.1 with the server acting as a resource server (RFC 9728 metadata, RFC 8707 resource indicators, Client ID Metadata Documents preferred over the now-deprecated Dynamic Client Registration).

### Cited Findings

Revision status
- "The **current** protocol version is **2026-07-28**." Version identifiers are `YYYY-MM-DD` strings marking "the last date backwards incompatible changes were made"; revisions are Draft, Current or Final. — [MCP Versioning](https://modelcontextprotocol.io/specification/versioning)
- The `latest` specification page is built on `schema/2026-07-28/schema.ts` and lists the base protocol as "Stateless, self-contained requests" with "Per-request capability negotiation". Server features are Resources, Prompts and Tools; the only listed client feature is Elicitation. — [MCP Specification (latest)](https://modelcontextprotocol.io/specification/latest)
- Features can now be marked Deprecated under a lifecycle policy with a minimum twelve-month window before removal (ninety days under an expedited exception). — [MCP Versioning](https://modelcontextprotocol.io/specification/versioning)

Revision history, 2025 to 2026
- `2025-03-26` (vs `2024-11-05`): added the OAuth 2.1 authorization framework; replaced HTTP+SSE with Streamable HTTP; added JSON-RPC batching; added tool annotations ("whether it is read-only or destructive"); added audio content and a `message` field on progress notifications. — [Changelog 2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26/changelog)
- `2025-06-18`: removed JSON-RPC batching; added structured tool output; classified MCP servers as OAuth Resource Servers with protected resource metadata; required clients to implement RFC 8707 Resource Indicators; added the security best practices page; added elicitation; added resource links in tool results; required the `MCP-Protocol-Version` HTTP header; added `title` fields and `_meta` on more types. — [Changelog 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/changelog)
- `2025-11-25`: OpenID Connect Discovery for authorization-server discovery; icons; incremental scope consent via `WWW-Authenticate`; tool-name guidance; URL-mode elicitation; tool calling in sampling; Client ID Metadata Documents as "a recommended client registration mechanism"; "experimental support for tasks" (SEP-1686); HTTP 403 required for invalid `Origin`; input validation errors to be returned as tool execution errors; JSON Schema 2020-12 as default dialect. — [Changelog 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/changelog)
- `2026-07-28` major changes: (1) protocol-level sessions and the `Mcp-Session-Id` header removed, list endpoints "no longer vary per-connection" (SEP-2567); (2) the `initialize`/`notifications/initialized` handshake removed, with protocol version and client capabilities carried in `_meta` on every request (SEP-2575); (3) mandatory `server/discover` RPC; (4) HTTP GET endpoint and `resources/subscribe` replaced by `subscriptions/listen`; (5) `ping`, `logging/setLevel` and `notifications/roots/list_changed` removed; (6) tasks moved out of core into an official extension (SEP-2663); (7) Multi Round-Trip Requests (MRTR) replace server-initiated requests such as `elicitation/create` (SEP-2322); (8) every result carries a required `resultType`; (9) SSE resumability (`Last-Event-ID`) removed, so "a broken response stream loses the in-flight request". — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- `2026-07-28` minor changes relevant to server authors: `extensions` field in capabilities; OpenTelemetry trace context in `_meta`; servers SHOULD return `tools/list` in deterministic order; required `Mcp-Method` and `Mcp-Name` HTTP headers; required `ttlMs` and `cacheScope` on list and read results; resource-not-found error code changed from `-32002` to `-32602`; `inputSchema`/`outputSchema` may use any JSON Schema 2020-12 keyword and `structuredContent` may be any JSON value. — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- `2026-07-28` deprecations: Roots, Sampling and Logging (SEP-2577); HTTP+SSE transport reclassified as Deprecated (SEP-2596); OAuth Dynamic Client Registration deprecated in favour of Client ID Metadata Documents (PR #2858). — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Earliest removal for Roots, Sampling, Logging and Dynamic Client Registration is the "first revision released on or after 2027-07-28"; for HTTP+SSE it is "three months after SEP-2596 reaches Final". No feature has been removed under the policy yet. — [Deprecated features registry](https://modelcontextprotocol.io/specification/2026-07-28/deprecated)

Transports
- Two standard transports: stdio ("newline-delimited messages over the standard streams of a client-launched subprocess") and Streamable HTTP ("each message is an HTTP POST to a single MCP endpoint; replies arrive as a JSON object or a request-scoped SSE stream"). Custom transports are allowed. "Servers do not initiate JSON-RPC requests and clients do not send JSON-RPC responses." — [Transports overview](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports)
- Streamable HTTP in `2026-07-28`: single endpoint supporting POST; GET stream endpoint and sessions removed; every POST must carry `MCP-Protocol-Version`, `Mcp-Method` and (for `tools/call`, `resources/read`, `prompts/get`) `Mcp-Name`; header values must match the body or the server returns `400` with error `-32020` (HeaderMismatch). — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- A `2026-07-28`-only server that receives older traffic SHOULD answer HTTP GET or DELETE with `405`, and ignore `Mcp-Session-Id` and `Last-Event-ID`. — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- HTTP+SSE (from `2024-11-05`): "New implementations SHOULD NOT adopt it; existing implementations SHOULD migrate to Streamable HTTP. It is eligible for removal in a future revision." Servers wanting to support old clients can keep hosting the old SSE and POST endpoints beside the new endpoint. — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)

Authorization (HTTP transports)
- "Authorization is OPTIONAL for MCP implementations." HTTP-based transports SHOULD conform; stdio implementations "SHOULD NOT follow this specification, and instead retrieve credentials from the environment." — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Basis: OAuth 2.1 (draft-ietf-oauth-v2-1-13), RFC 8414, RFC 7591, RFC 8707, RFC 9728, RFC 9207, Client ID Metadata Documents draft-00, OpenID Connect Discovery. A protected MCP server "acts as an OAuth 2.1 resource server"; the authorization server may be separate. — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- "MCP servers MUST implement OAuth 2.0 Protected Resource Metadata (RFC9728)", and clients MUST use it for authorization-server discovery. — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Clients MUST send the RFC 8707 `resource` parameter in both authorization and token requests, naming the MCP server's canonical URI. Servers "MUST validate that access tokens were issued specifically for them as the intended audience" and "MUST NOT accept or transit any other tokens." Tokens go in the `Authorization: Bearer` header on every request and never in the query string. — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Scope handling: servers SHOULD put a `scope` in the `WWW-Authenticate` challenge; insufficient scope at runtime SHOULD produce `403` with `error="insufficient_scope"`; clients do step-up authorization and accumulate scopes. — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- New in `2026-07-28`: clients MUST validate the RFC 9207 `iss` parameter before redeeming an authorization code. — [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Client registration priority: (1) pre-registered client information, (2) Client ID Metadata Documents if the authorization server advertises `client_id_metadata_document_supported`, (3) Dynamic Client Registration as fallback, (4) prompt the user. Dynamic Client Registration "is deprecated as of protocol version `2026-07-28`". — [Client Registration](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration)

Server primitives and newer features
- Tool definition fields: `name`, `title`, `description`, `icons`, `inputSchema`, `outputSchema`, `annotations`, `_meta`. — [Schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema)
- Tool annotations and defaults: `readOnlyHint` (default false), `destructiveHint` (default true), `idempotentHint` (default false), `openWorldHint` (default true), `title`. "All properties in `ToolAnnotations` are **hints**... Clients should never make tool use decisions based on `ToolAnnotations` received from untrusted servers." — [Schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema)
- Structured output: results may carry `structuredContent`; if `outputSchema` is given, "Servers MUST provide structured results that conform to this schema" and "Clients SHOULD validate". For backwards compatibility a tool returning structured content SHOULD also return the serialized JSON in a text block. The page notes `structuredContent` "is unrelated to LLM 'structured outputs'". — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Tool result content types: text, image, audio, `resource_link`, embedded resource. Resource links "are not guaranteed to appear in the results of a `resources/list` request." — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Errors: protocol errors (unknown tool, malformed request) are JSON-RPC errors; tool execution errors (validation, business logic, API failures) are results with `isError: true` so the model can self-correct. — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- `tools/list` "MUST NOT vary per-connection" but "MAY vary by the authorization presented on the request — for example, returning only the tools the caller's granted scopes permit". — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Stateful tools (non-normative): with no protocol session, servers keep cross-call state by "returning an explicit handle from a creation tool and accepting that handle as an argument on subsequent calls". — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Elicitation has form mode (flat schema of strings, numbers, booleans, enums) and URL mode (out-of-band, introduced `2025-11-25`). In `2026-07-28` it is delivered inside an `InputRequiredResult` and answered by the client retrying the original request with `inputResponses`. Responses are `accept`, `decline` or `cancel`. — [Elicitation](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation)
- "Servers MUST NOT use form mode elicitation to request sensitive information such as passwords, API keys, access tokens, or payment credentials"; URL mode is required for those. — [Elicitation](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation)

### Inferences
- A server designed today should treat tools as its primary surface and avoid depending on Roots, Sampling or MCP-level Logging, all three of which are scheduled for removal no earlier than mid-2027.
- "Sampling" being deprecated with the migration path "integrate directly with LLM provider APIs" is a direct argument for the application owning its own model gateway (question 8) and not borrowing the host's model through MCP.
- Because `tools/list` may vary by authorization but not by connection, per-tool visibility has to be driven by token scopes, not by session state.

### Gaps
- The date on which SEP-2596 reached (or will reach) Final was not checked, so the earliest removal date of the HTTP+SSE transport is unknown.
- Resources and Prompts pages for `2026-07-28` were not read individually; only the Tools page and changelog were. Details such as resource templates and prompt arguments are UNVERIFIED for this revision.
- No list was found of which host applications already send `2026-07-28` requests versus `2025-11-25`. The official clients page URL now redirects to a general introduction with no per-client revision table.

## 2. Long-running operations in MCP: tasks, progress, cancellation, and the fallback pattern

### Takeaway
There is a standard mechanism, but it is an opt-in extension (`io.modelcontextprotocol/tasks`), not core protocol, and host support is close to nil: the official extension matrix shows no mainstream host application supporting Tasks, and the official Python SDK does not implement it yet. Progress notifications and cancellation are core and usable, but with resumability removed a dropped connection loses a synchronous call, so a server that cannot assume task support should expose explicit job-handle tools.

### Cited Findings
- Tasks were "experimental" in core in `2025-11-25` (SEP-1686) and were moved "out of the core protocol and into an official extension (`io.modelcontextprotocol/tasks`)" in `2026-07-28`. The redesign "replaces the blocking `tasks/result` method with polling via `tasks/get` and a new `tasks/update` for client-to-server input, removes `tasks/list`, and allows servers to return task handles unsolicited without per-request opt-in" (SEP-2663). — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- How it works: the client declares the extension in per-request capabilities; the server may answer a request with `CreateTaskResult` (`resultType: "task"`) holding `taskId`, status, `ttlMs` and `pollIntervalMs`; the client polls `tasks/get`; statuses are `working`, `input_required`, `completed`, `failed`, `cancelled`; `tasks/cancel` is cooperative ("the server acknowledges the intent but is not obligated to stop the work"). — [Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview)
- "Never return a task to a client that did not declare support." — [Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview)
- "MCP Tasks is an extension to the core MCP specification. Host support varies by client." — [Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview)
- The ext-tasks repository calls itself "the official Model Context Protocol Tasks extension" and labels schema version `2026-07-28` "Stable" and `draft` "Development". The only implementation it names is the TypeScript package `@modelcontextprotocol/ext-tasks`; its Releases section is empty. — [modelcontextprotocol/ext-tasks](https://github.com/modelcontextprotocol/ext-tasks)
- Client support in practice: in the community-maintained extension support matrix the Tasks column is empty for every listed host application (including the major chat assistants, IDE assistants and coding agents), every developer tool and every gateway. The only non-empty Tasks cell is one agent framework marked "Partial". — [Extension Support Matrix](https://modelcontextprotocol.io/extensions/client-matrix)
- Official Python SDK: v2.0.0 release notes list as a known gap "The tasks extension (SEP-2663) is not included." The experimental Tasks API from v1 was removed. — [python-sdk releases](https://github.com/modelcontextprotocol/python-sdk/releases); [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/)
- FastMCP implements the extension from 4.0.0 through the separate `fastmcp-tasks` package (`pip install "fastmcp[tasks]"`), negotiated only over `2026-07-28` connections. A tool marked `task=True` defaults to mode `"optional"`: it "runs synchronously for a client without the tasks capability, and as a background task for one with it". Mode `"required"` returns a missing-capability error to clients that did not opt in. The default backend is in-memory and ephemeral; Redis or Valkey is needed for persistence and extra workers. — [FastMCP background tasks](https://gofastmcp.com/servers/tasks)
- Progress (core): the client puts a `progressToken` in request `_meta`; the server MAY send `notifications/progress` with `progress`, optional `total` and `message`; progress "MUST increase with each notification". — [Progress](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/progress)
- On Streamable HTTP, progress notifications flow only on the SSE response stream of the request they relate to, not on the `subscriptions/listen` stream. — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- Cancellation (core): on stdio the client sends `notifications/cancelled`; on Streamable HTTP "closing the SSE response stream MUST be treated by the server as cancellation of that request." — [Transports overview](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports); [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- No resumption: "A broken response stream loses the in-flight request; clients MUST re-issue it as a new request with a new request ID." — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- The Tasks overview itself motivates not blocking: "Many clients and transport intermediaries impose timeouts that make this impractical beyond a few seconds." — [Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview)
- Handle design guidance from the spec: validate the caller's authorization against the handle on every call; use opaque, high-entropy identifiers; state the retention period in the creation tool's description; return a tool execution error for expired or unknown handles. — [Tools: Stateful Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)

### Inferences
- The recommended pattern when client support is uncertain is not stated as such in the specification. It follows from three cited facts: task support is absent in hosts, a broken stream loses a synchronous call, and the spec's own guidance for cross-call state is an explicit server-minted handle. The portable design is therefore a trio of ordinary tools: `submit_x` returns a job id immediately, `get_x_status(job_id)` returns state and progress, `get_x_result(job_id)` returns the output, with an optional `cancel_x(job_id)`.
- That trio can be layered so the Tasks extension is an optimisation: the same job table backs both the explicit tools and, where the client declares the extension, a `CreateTaskResult`. FastMCP's `"optional"` mode does not give this by itself, because without the capability it runs the tool synchronously.
- For a single-user PostgreSQL application, the job table can live in PostgreSQL; the Redis backend FastMCP needs for durable tasks is avoidable if the explicit-tools pattern is used.
- The matrix and FastMCP's own documentation disagree: FastMCP documents a task-capable client, but its matrix row shows no Tasks support. The matrix is community-maintained and may lag.

### Gaps
- SEP-2663's formal status (Accepted, Final) was not read.
- No primary source was found that names the "submit job, poll status, fetch result" tool trio as an officially recommended pattern; it is an inference.
- Actual timeout values that individual hosts apply to synchronous tool calls were not researched.

## 3. Version negotiation and compatibility with older clients

### Takeaway
There is no handshake any more: each request names its version and the server accepts it or answers `UnsupportedProtocolVersionError` with the list it supports. A server that wants to keep working with `2025-11-25`-and-earlier clients must be "dual-era" (answer `initialize` with legacy session semantics and also serve stateless requests); both maintained Python frameworks do this from one endpoint without configuration.

### Cited Findings
- "Every request declares the protocol version it is using via the `io.modelcontextprotocol/protocolVersion` key in its `_meta` field, and the server accepts or rejects each request independently." On HTTP the same value is in the `MCP-Protocol-Version` header. — [MCP Versioning](https://modelcontextprotocol.io/specification/versioning)
- If the version is unsupported the server "MUST respond with an `UnsupportedProtocolVersionError`" (code `-32022`) listing supported versions; the client SHOULD retry with a mutual version. — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- "Servers MUST implement `server/discover`", which returns supported versions, capabilities and identity; calling it is optional for clients. — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- Terminology: Modern = `2026-07-28` and later; Legacy = `2025-11-25` and earlier; Dual-era = supports both. — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- Compatibility matrix: Legacy client with Modern-only server "Fails... Legacy clients have no fall-forward mechanism." Legacy client with Dual-era server "Works. The server answers `initialize` and serves the client according to the negotiated legacy revision." Modern client with Legacy server fails. — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- A dual-era server "selects its behavior from how the client opens": modern `_meta` means stateless service; an `initialize` request selects legacy semantics scoped to the process (stdio) or session (HTTP). It "MAY serve both eras concurrently on the same endpoint or process." — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- A modern-only server "SHOULD name the protocol versions it supports in any error it returns to an `initialize` request". — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- Clients detect a server's era on stdio by probing `server/discover`, and on HTTP by attempting a modern request and inspecting the body of a `400`. — [Versioning and Compatibility](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- A server MAY treat a request with no `MCP-Protocol-Version` header as `2025-03-26` if it supports such clients. — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- Clients "MUST treat results from earlier-protocol servers that omit [`resultType`] as `"complete"`". — [Changelog 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Official Python SDK v2: "the `streamable_http_app()` you already deploy serves both"; requests are routed by the `MCP-Protocol-Version` header. Legacy clients get an `Mcp-Session-Id` and a record in an in-process dict (so multiple workers need sticky routing); `stateless_http=True` affects only the legacy leg. — [Serving legacy clients](https://py.sdk.modelcontextprotocol.io/run/legacy-clients/index.md)
- In the SDK, `ctx.elicit()` works only on legacy connections and raises `NoBackChannelError` on `2026-07-28` connections; `Resolve(fn)` works on both. — [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/); [Serving legacy clients](https://py.sdk.modelcontextprotocol.io/run/legacy-clients/index.md)
- The SDK client defaults to `mode="auto"` (one `server/discover` probe, then fall back to `initialize`); `mode="legacy"` forces the handshake; the only pinnable modern version "today... is exactly `["2026-07-28"]`". — [Protocol versions](https://py.sdk.modelcontextprotocol.io/protocol-versions/index.md)
- FastMCP 4.0.0: "One deployment serves both the new protocol and legacy clients, negotiated per connection." — [FastMCP updates](https://gofastmcp.com/updates)

### Inferences
- For a server meant to be used from several host applications in late 2026, dual-era support is not optional in practice: a modern-only server silently fails for every legacy client, and legacy clients cannot upgrade themselves.
- Tool code should be written once against the modern pattern (no server-initiated calls; user input through the framework's cross-era resolver) so the same handler works for both eras.
- For a single-process, single-user deployment the legacy in-process session dictionary is harmless; it becomes a constraint only with multiple workers.

### Gaps
- The SDK documentation names only "up to `2025-11-25`" for the legacy era and does not enumerate which older revisions (`2025-06-18`, `2025-03-26`, `2024-11-05`) it negotiates. UNVERIFIED.

## 4. Python implementation: official SDK, FastMCP, mounting in FastAPI, stdio, authentication, authorization, testing, OpenAPI generators

### Takeaway
Two maintained options exist and they have diverged: the official SDK (`mcp` 2.3.0, MIT) whose high-level class was renamed from `FastMCP` to `MCPServer` in v2, and standalone FastMCP (`fastmcp` 4.2.7, Apache-2.0) which builds on SDK v2 and adds per-tool authorization, OAuth providers, the tasks extension and OpenAPI generation. Both mount into FastAPI as an ASGI sub-application and both require the host application's lifespan to start the MCP session manager.

### Cited Findings

Official SDK status
- `mcp` latest version on PyPI is 2.3.0; licence MIT; `requires_python >=3.10` per PyPI metadata. — [PyPI mcp JSON](https://pypi.org/pypi/mcp/json)
- The README states "Python 3.11+", which conflicts with the PyPI metadata above. — [python-sdk README](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/main/README.md)
- v2.0.0 was released 28 July 2026 and "supports the 2026-07-28 revision and... serves every earlier revision from the same server"; v2.3.0 was released 2 October 2026 and is marked Latest. — [python-sdk releases](https://github.com/modelcontextprotocol/python-sdk/releases)
- "v1.x is in maintenance mode and will only receive security fixes from now on"; projects not ready to migrate should pin e.g. `mcp>=1.28,<2`. Last 1.x release seen: v1.30.0 on 7 September 2026. — [python-sdk releases](https://github.com/modelcontextprotocol/python-sdk/releases)
- v2 breaking changes include: "`FastMCP` is renamed to `MCPServer`" (`from mcp.server import MCPServer`); `MCP_*` environment variables removed; request bodies over 4 MiB rejected with HTTP 413; WebSocket transport removed; transport options moved from the constructor to `run()` and the app builders; low-level `Server` takes handlers in its constructor and no longer validates tool arguments against the input schema. — [python-sdk releases](https://github.com/modelcontextprotocol/python-sdk/releases); [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/)
- Importing `mcp.server.fastmcp` in 2.x produces a warning that points to the migration guide. — [python-sdk releases](https://github.com/modelcontextprotocol/python-sdk/releases)
- The SDK emits `MCPDeprecationWarning` for roots, sampling and MCP-level logging (`ctx.info()` and similar). — [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/)

FastMCP status
- `fastmcp` latest is 4.2.7, uploaded 2026-12-04; licence Apache-2.0; `requires_python >=3.11`; it depends on `fastmcp-slim[client,server]==4.2.7`, with `fastmcp-tasks` and `fastmcp-events` as extras. — [PyPI fastmcp 4.2.7 JSON](https://pypi.org/pypi/fastmcp/4.2.7/json); [PyPI fastmcp JSON](https://pypi.org/pypi/fastmcp/json)
- Release line: 3.0.0 (18 Feb 2026, provider/transform architecture, granular authorization, CIMD, OpenTelemetry); 3.3.0 (15 May 2026, `fastmcp-slim` packaging); 4.0.0 (31 Aug 2026, "stable release for the new MCP protocol and the rewritten Python SDK v2"); 4.2.7 (4 Dec 2026). A 3.x line is still patched (3.4.13 on the same day). — [FastMCP updates](https://gofastmcp.com/updates)
- 4.0 breaking changes: "server-initiated sampling and roots were removed from the server API, and 3.x-era compatibility shims were dropped." — [FastMCP updates](https://gofastmcp.com/updates)
- FastMCP 1.0 was adopted into the official SDK in December 2024; the standalone project has continued separately since. — [FastMCP updates](https://gofastmcp.com/updates)

Mounting into FastAPI and running over stdio
- Official SDK: `mcp.streamable_http_app()` returns a Starlette app with one route `/mcp`. Mount it in the host app; set `streamable_http_path="/"` to make the mount prefix the full endpoint path. "A mounted sub-application's lifespan never runs, so the host app's lifespan must enter `mcp.session_manager.run()`"; omitting it fails the first request with `RuntimeError: Task group is not initialized`. — [SDK: Add to an existing app](https://py.sdk.modelcontextprotocol.io/run/asgi/index.md)
- Official SDK: "By default the app accepts only requests addressed to localhost. Behind a real hostname, every request gets `421 Misdirected Request`" until `transport_security=TransportSecuritySettings(allowed_hosts=..., allowed_origins=...)` is passed; an untrusted origin gets `403`. — [SDK: Add to an existing app](https://py.sdk.modelcontextprotocol.io/run/asgi/index.md)
- Official SDK: routes added with `@mcp.custom_route(...)` "are never authenticated". — [SDK: Add to an existing app](https://py.sdk.modelcontextprotocol.io/run/asgi/index.md)
- Official SDK: `mcp.run()` with no arguments uses stdio; because stdout carries the protocol, use `logging` (stderr) and never `print()`. `mcp.run(transport="streamable-http", port=...)` serves HTTP; defaults are host `127.0.0.1`, port `8000`, path `/mcp`, 4 MiB body limit. The `sse` transport is still offered but the docs advise against new work on it. — [SDK: Running your server](https://py.sdk.modelcontextprotocol.io/run/index.md)
- FastMCP: `mcp_app = mcp.http_app(path="/")`, then `app = FastAPI(lifespan=mcp_app.lifespan)` and `app.mount("/mcp", mcp_app)`. If the app already has a lifespan, use `combine_lifespans` from `fastmcp.utilities.lifespan`. Without the lifespan, "Session manager won't initialize". — [FastMCP FastAPI integration](https://gofastmcp.com/integrations/fastapi)
- FastMCP: `mcp.run()` defaults to stdio; `mcp.run(transport="http", host="127.0.0.1", port=8000)` serves Streamable HTTP at `/mcp`; SSE is "Legacy... still supported for backward compatibility". CLI: `fastmcp run server.py --transport http --port 8080`. — [FastMCP running a server](https://gofastmcp.com/deployment/running-server)

Authentication and per-tool authorization
- Official SDK: implement `TokenVerifier.verify_token(token) -> AccessToken | None`, and pass it with `AuthSettings(issuer_url, resource_server_url, required_scopes)`. The SDK serves RFC 9728 metadata at `/.well-known/oauth-protected-resource/mcp` and answers unauthenticated requests with `401` pointing to it. `validate_token_resource` (audience check) "defaults to off for now, with a warning, and will default to on in 3.0". — [SDK: Authorization](https://py.sdk.modelcontextprotocol.io/run/authorization/index.md)
- Official SDK: it does not ship an authorization server (a legacy `auth_server_provider=` exists, "new servers should not use it"). It has no built-in per-tool scope mechanism: `required_scopes` applies to every request, and per-tool rules are written by reading `get_access_token()` in the handler. Authorization is never consulted over stdio or by the in-memory test client. — [SDK: Authorization](https://py.sdk.modelcontextprotocol.io/run/authorization/index.md)
- FastMCP authentication options: `JWTVerifier`/`TokenVerifier` (validate tokens issued elsewhere), `RemoteAuthProvider` (identity providers with Dynamic Client Registration), `OAuthProxy` (providers without it), `OAuthProvider` (full server; "avoid unless you have compelling reasons"), `MultiAuth` (3.1.0+). "Servers default to `auth=None`, so HTTP endpoints accept unauthenticated requests unless you configure a provider." — [FastMCP authentication](https://gofastmcp.com/servers/auth/authentication)
- FastMCP per-component authorization (3.0.0+): `@mcp.tool(auth=require_scopes("write"))`; also `require_roles` (4.0.0+), `restrict_tag`, custom callables over `AuthContext`, and server-wide `AuthMiddleware`. "Unauthorized components are hidden from list responses, and direct lookups return not-found." — [FastMCP authorization](https://gofastmcp.com/servers/authorization)
- FastMCP over stdio: "`get_access_token()` returns `None` and all auth checks are skipped." — [FastMCP authorization](https://gofastmcp.com/servers/authorization)

Testing
- Official SDK: `Client(mcp)` gives an in-memory connection and replaces v1's `create_connected_server_and_client_session()`. It negotiates `2026-07-28` by default, "so a tool calling `ctx.elicit()` can fail a test that passed on v1". — [What's new in v2](https://py.sdk.modelcontextprotocol.io/whats-new/)
- FastMCP: `Client(server)` "runs real FastMCP dispatch and protocol handling without opening a socket". Helpers in `fastmcp.utilities.tests`: `asgi_client(server)` (in-process HTTP including auth and lifespan), `asgi_server(server)`, `run_server_async(server)` (real uvicorn socket). `StaticTokenVerifier` supplies test-only tokens. — [FastMCP tests](https://gofastmcp.com/development/tests); [FastMCP FastAPI integration](https://gofastmcp.com/integrations/fastapi)

Generating tools from FastAPI or OpenAPI
- FastMCP: `FastMCP.from_fastapi(app=app)` and the OpenAPI integration; "FastMCP converts every endpoint in your OpenAPI specification into an MCP Tool" by default. Curation through `RouteMap`, `MCPType.EXCLUDE`, `route_map_fn`, `mcp_names`, `mcp_component_fn`. — [FastMCP OpenAPI integration](https://gofastmcp.com/integrations/openapi)
- Documented drawbacks: "LLMs achieve **significantly better performance** with well-designed and curated MCP servers" than with auto-converted ones; "We recommend using the FastAPI integration for bootstrapping and prototyping". — [FastMCP FastAPI integration](https://gofastmcp.com/integrations/fastapi)
- Further documented caveats: component names come from FastAPI operation IDs, which are auto-generated as e.g. `get_user_users__user_id__get` unless set explicitly; upstream error bodies are relayed to callers unless `mask_error_details=True`; client headers are forwarded to the API except `Authorization`, `Cookie` and transport headers; schemas for discriminated bodies allow invalid field combinations. — [FastMCP OpenAPI integration](https://gofastmcp.com/integrations/openapi); [FastMCP FastAPI integration](https://gofastmcp.com/integrations/fastapi)
- `fastapi-mcp` (separate project): latest version 0.4.0, uploaded 2025-07-28; MIT. — [PyPI fastapi-mcp JSON](https://pypi.org/pypi/fastapi-mcp/json)

### Inferences
- The name "FastMCP" now refers only to the standalone project. Code samples that import `mcp.server.fastmcp` are v1-era and will warn or break on `mcp` 2.x.
- For a server exposing consequential actions, FastMCP's declarative per-tool `auth=` and its hide-from-list behaviour is the differentiator; with the official SDK the same control is hand-written in each handler.
- Per-tool authorization does nothing over stdio in either framework. Any safety control that must hold for local clients (confirmation, limits, read-only mode) has to live in the tool's own logic, not in the auth layer.
- `fastapi-mcp` has had no release for more than sixteen months and predates both `2025-11-25` and `2026-07-28`; it should be treated as unmaintained for planning purposes.
- Auto-generation's default (every route becomes a tool) is the opposite of what a financial application wants. Hand-written, task-shaped tools with explicit annotations and output schemas are the documented better practice.
- The SDK's audience check being off by default until 3.0 means a deployment must set `validate_token_resource` explicitly to satisfy the specification's MUST on audience validation.

### Gaps
- The exact dependency relationship between `fastmcp-slim` 4.x and `mcp` 2.x (version pin) was not read from package metadata.
- FastMCP's default bind host for HTTP is not stated on its running-server page; examples pass `127.0.0.1` explicitly. UNVERIFIED.
- Whether FastMCP applies Host/Origin validation by default was not confirmed; the release notes say 3.4.x added "Host/Origin validation" hardening without stating defaults.
- The PyPI versus README disagreement on the SDK's minimum Python version (3.10 or 3.11) is unresolved.

## 5. MCP security guidance and mitigations for consequential actions

### Takeaway
The official security page is mostly about authorization-layer attacks (confused deputy, token passthrough, SSRF, handle hijacking, local server compromise); guidance on prompt injection and tool poisoning comes from the Tools page's short security list and from third parties, all of which agree that no filter is reliable and that the defence is architectural: least privilege, human approval for high-risk actions, and keeping untrusted content from triggering consequential actions.

### Cited Findings

Official specification guidance
- Streamable HTTP servers "MUST validate the `Origin` header on all incoming connections to prevent DNS rebinding attacks" (invalid means HTTP 403); "when running locally, servers SHOULD bind only to localhost (127.0.0.1) rather than all network interfaces"; servers "SHOULD implement proper authentication for all connections". — [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- Local servers SHOULD "use the `stdio` transport to limit access to just the MCP client", or if using HTTP "require an authorization token" or use "unix domain sockets or other IPC mechanisms with restricted access". Listed attack: "An attacker accesses an insecure local server that's left running on localhost via DNS rebinding". — [Security Best Practices](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
- Token passthrough: "MCP servers MUST NOT accept any tokens that were not explicitly issued for the MCP server." Risks named: bypassed rate limiting and validation, broken audit trail, stolen tokens used through the server as a proxy. — [Security Best Practices](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
- Confused deputy applies to MCP proxy servers using a static client ID against a third-party authorization server; such proxies "MUST implement per-client consent", exact-match redirect URI validation and single-use `state` values set only after consent. — [Security Best Practices](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
- State handle hijacking: servers "MUST NOT treat possession of a state handle as authentication", SHOULD use secure random handles and "bind handles server-side to the authenticated user". — [Security Best Practices](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
- Scope minimisation: start with a minimal scope set, elevate through targeted challenges, avoid wildcard scopes, and do not treat "claimed scopes in token as sufficient without server-side authorization logic". — [Security Best Practices](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
- Tools page: "there SHOULD always be a human in the loop with the ability to deny tool invocations"; applications SHOULD "present confirmation prompts to the user for operations". — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Tools page: servers MUST "validate all tool inputs", "implement proper access controls", "rate limit tool invocations", "sanitize tool outputs". Clients SHOULD prompt for confirmation on sensitive operations, show tool inputs before calling, "validate tool results before passing to LLM", implement timeouts and log tool usage. — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- "Clients MUST consider tool annotations to be untrusted unless they come from trusted servers." — [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- The specification states its own limit: "MCP itself cannot enforce these security principles at the protocol level". — [MCP Specification (latest)](https://modelcontextprotocol.io/specification/latest)
- Sensitive input (credentials, payment details) must use URL-mode elicitation so it never passes through the client or model context. — [Elicitation](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation)

Third-party guidance
- OWASP LLM01:2025: indirect prompt injection occurs when "an LLM accepts input from external sources, such as websites or files"; "it is unclear if there are fool-proof methods of prevention for prompt injection". Seven mitigations: constrain model behaviour; define and validate expected output formats; input and output filtering; "enforce privilege control and least privilege access"; "require human approval for high-risk actions"; "segregate and identify external content"; adversarial testing. — [OWASP LLM01:2025 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- OWASP MCP Top 10 (beta, 2025 edition): MCP01 token mismanagement and secret exposure; MCP02 privilege escalation via scope creep; MCP03 tool poisoning; MCP04 supply chain attacks; MCP05 command injection; MCP06 prompt injection via contextual payloads; MCP07 insufficient authentication and authorization; MCP08 lack of audit and telemetry; MCP09 shadow MCP servers; MCP10 context injection and over-sharing. — [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/)
- Tool poisoning (Invariant Labs, 2025-04-01): "malicious instructions are embedded within MCP tool descriptions that are invisible to users but visible to AI models". Rug pull: "a malicious server can change the tool description after the client has already approved it". Shadowing: a malicious server's description "modifies the agent's behavior with respect to a trusted service or tool". Mitigations: distinguish user-visible from model-visible text; "pin the version of the MCP server and its tools"; "stricter boundaries and dataflow controls between different MCP servers". — [Invariant Labs: Tool Poisoning Attacks](https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks)
- "Lethal trifecta" (16 June 2025): an agent is exploitable when it combines "access to your private data", "exposure to untrusted content" and "the ability to externally communicate". MCP "encourages users to mix and match tools from different sources". Guardrails claiming to catch 95% of attacks are "very much a failing grade"; once an agent has ingested untrusted input it "must be constrained so that it is impossible for that input to trigger any consequential actions". — [Simon Willison: The lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)

### Inferences
Concrete mitigations for a server exposing consequential (for example financial) actions, assembled from the cited guidance:
- Split the surface: read-only tools annotated `readOnlyHint: true`, and a small set of write tools annotated `destructiveHint` and `idempotentHint` truthfully. Annotations inform the host's confirmation UI but are hints, so the server must not rely on them.
- Enforce on the server side, not in the prompt: per-tool scopes, hard limits (amount, count, rate), allow-lists of targets, and idempotency keys, all checked in code (OWASP items 4 and 5; Tools page server MUSTs).
- Make consequential actions two-step: a `prepare` tool returns a preview and an opaque, short-lived, user-bound handle; a separate `commit` tool, or an out-of-band confirmation in the application's own UI, executes it. This keeps a human in the loop even when the host application auto-approves tools, and it is the same explicit-handle pattern the spec recommends.
- Treat every retrieved document, web page, filing or note as untrusted data: return it as clearly delimited content (or as `structuredContent` with typed fields), never interpolate it into tool descriptions, and do not let a session that has read untrusted content call write tools without fresh human approval (Willison; OWASP item 6).
- Break the trifecta by construction: the agent that reads untrusted content should have no tool that sends data outward, and outbound network access from tools should be allow-listed.
- Keep tool descriptions static and versioned so hosts that pin descriptions do not see spurious changes.
- For a single-user workstation deployment: prefer stdio for local hosts; if HTTP is used, bind to `127.0.0.1`, keep Host and Origin validation on, and still require a bearer token, because other local processes and browser pages can reach localhost.
- Log every tool call with arguments, caller identity and result status (OWASP MCP08; Tools page).
- Because form-mode elicitation is forbidden for credentials and payment details, any secret entry belongs in the application's own web UI reached through URL-mode elicitation.

### Gaps
- The official security best practices page, as read, has no section titled prompt injection or tool poisoning; the only official statements found are the short lists on the Tools page. Whether another official page covers these was not established.
- No primary source was found that quantifies how often current host applications show full tool descriptions or annotations to users.
- Vendor write-ups on agent permission design (for example a "rule of two" formulation) were not retrieved in this session and are not cited.

## 6. Local model serving: OpenAI-compatible servers, tool calling and structured output limits, hardware

### Takeaway
Four local servers expose an OpenAI-compatible `/v1/chat/completions` with tools today, and three of them also expose a Responses-style endpoint; they differ mainly in how tool calls are parsed and whether arguments are grammar-constrained. On a 30 GB machine, current tool-capable open-weight models at 4-bit quantisation range from about 5 GB (8 to 9B) to about 20 GB (27 to 32B), with 35B-class models (about 37 GB) out of reach; without a GPU expect interactive speed only from the small end or from sparse mixture-of-experts models.

### Cited Findings

Server A: Ollama (v0.40.21, released 4 December 2026)
- Latest stable release v0.40.21 on 4 December; it bundles llama.cpp and an MLX runner. — [Ollama releases](https://github.com/ollama/ollama/releases)
- OpenAI-compatible endpoints: `/v1/chat/completions`, `/v1/responses` ("added in v0.13.3; stateless only"), `/v1/completions`, `/v1/embeddings`, `/v1/models`. Chat completions supports streaming, JSON mode, vision, tools, `response_format`, `reasoning_effort`. **Unsupported on chat completions: `tool_choice`, `logit_bias`, `user`, `n`**; logprobs unsupported. Responses does not support `previous_response_id` or `conversation`. — [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)
- Native `/api/chat` accepts a `tools` array and returns `tool_calls`; parallel calls and streaming of tool calls are supported; the docs suggest telling the model "that it is in a loop and can make multiple tool calls". — [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling)
- Structured outputs: pass a JSON schema in `format`; "Structured outputs work through the OpenAI-compatible API via `response_format`"; the docs advise also putting the schema in the prompt and lowering temperature. — [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
- Default context length depends on VRAM: under 24 GiB uses 4k, 24 to 48 GiB uses 32k, 48 GiB or more uses 256k. Agent and tool workloads "should be set to at least 64000 tokens"; "Setting a larger context length will increase the amount of memory required". `ollama ps` shows the CPU/GPU split. — [Ollama context length](https://docs.ollama.com/context-length)

Server B: llama.cpp `llama-server`
- Offers "OpenAI API compatible chat completions, responses, and embeddings routes" and "Anthropic Messages API compatible chat completions"; `response_format` supports plain JSON and schema-constrained JSON; grammars via `--grammar`; default host `127.0.0.1`; `--api-key` supported. — [llama.cpp server README](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md)
- "OpenAI-style function calling is supported with the `--jinja` flag", and may need `--chat-template-file` to get a tool-capable template. Native handlers exist for a named list of model templates; others fall back to a Generic handler which "may consume more tokens and be less efficient than a model's native format". — [llama.cpp function calling](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/docs/function-calling.md)
- "Multiple/parallel tool calling is supported on some models but disabled by default" (enable with `"parallel_tool_calls": true`). "Beware of extreme KV quantizations (e.g. `-ctk q4_0`), they can substantially degrade the model's tool calling performance." — [llama.cpp function calling](https://raw.githubusercontent.com/ggml-org/llama.cpp/master/docs/function-calling.md)

Server C: vLLM (0.35.0, Apache-2.0, Python 3.11 to 3.14)
- Version and licence. — [PyPI vllm JSON](https://pypi.org/pypi/vllm/json)
- Tool calling needs `--enable-auto-tool-choice` and a `--tool-call-parser` matched to the model. `tool_choice` supports `auto`, `required`, named and `none`; named and required use constrained decoding. With `auto`, "arguments may occasionally be malformed or violate the function's parameter schema" unless strict mode is set; for named and required, "You are guaranteed a validly-parsable function call - not a high-quality one." — [vLLM tool calling](https://docs.vllm.ai/en/latest/features/tool_calling/)
- "Structured outputs are supported by default in the OpenAI-Compatible Server", via `response_format` `json_schema` or the `structured_outputs` extra parameter; backends xgrammar and guidance; the old `guided_*` fields were removed in v0.12.0. Constraints on reasoning models activate only after the reasoning block ends. — [vLLM structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/)

Server D: LM Studio
- Tool calling through `/v1/chat/completions` and `/v1/responses`; an Anthropic-compatible Messages section also exists in its documentation. Models with native tool support are handled by their own format; all others get "a custom system prompt and a default tool-call format" and "results will vary by model". Smaller models "may output improperly formatted tool calls", which are then returned as plain `content`. — [LM Studio tool use](https://lmstudio.ai/docs/developer/openai-compat/tools)
- Structured output via `response_format` `json_schema`; GGUF models use llama.cpp grammar sampling and MLX models use Outlines. "Not all models are capable of structured output, particularly LLMs below 7B parameters." — [LM Studio structured output](https://lmstudio.ai/docs/developer/openai-compat/structured-output)
- Headless: `llmster` daemon (`lms daemon up`) "can run on Linux boxes... without the GUI". — [LM Studio headless](https://lmstudio.ai/docs/developer/core/headless)

Models and memory
- Models tagged with the tools capability and locally downloadable as of this date include families at 1.7B, 9B, 26 to 27B, 30B (3B active), 35B and larger; several of the newest flagship entries are cloud-only. — [Ollama library: tools](https://ollama.com/search?c=tools)
- Download sizes at default (4-bit) quantisation: 8B about 5.2 GB; 14B about 9.3 GB; 30B sparse (3B active) about 19 GB; 32B dense about 20 GB. Same family at 8-bit: 14B is 16 GB, 32B is 35 GB. — [Ollama qwen3 tags](https://ollama.com/library/qwen3/tags)
- A 20B open-weight model: 14 GB, 128K context; its 120B sibling: 65 GB. — [Ollama gpt-oss tags](https://ollama.com/library/gpt-oss/tags)
- A current 27B vision-and-tools model: 18 GB at Q4_K_M, 30 GB at Q8_0, 256K context. — [Ollama qwen3.8 tags](https://ollama.com/library/qwen3.8/tags)
- A current 9B tools model: 6.6 GB at Q4_K_M, 10 GB at Q8_0, 256K context. — [Ollama mimo-v2.6 tags](https://ollama.com/library/mimo-v2.6/tags)
- A 30B mixture-of-experts model with 3B active parameters: 25 GB at Q4_K_M, 35 GB at Q8_0. — [Ollama nemotron-3.5-lightning tags](https://ollama.com/library/nemotron-3.5-lightning/tags)
- The newest 35B (3B active) flagship: 37 GB at Q4_K_M, 114 GB at BF16. — [Ollama qwen4 tags](https://ollama.com/library/qwen4/tags)

### Inferences
- Portable subset across all four servers: `/v1/chat/completions` with `tools`, streaming, and `response_format` JSON schema. Do not depend on `tool_choice` (one server ignores it), on logprobs, or on stateful Responses features.
- Tool-call reliability is a property of the model plus its chat template and parser, not of the server. The gateway should validate every tool call's arguments against the JSON schema and retry or repair, because only constrained modes guarantee parseable arguments and none guarantee sensible ones.
- Fit on the target machine (16 cores, about 30 GB RAM, GPU not specified): weights must fit alongside PostgreSQL, the application and the context cache. Roughly, about 5 to 14 GB models leave comfortable headroom; 18 to 20 GB models (27 to 32B at 4-bit) fit but leave about 10 GB for everything else and a modest context; the 25 GB model is marginal; 37 GB does not fit. With a 24 GB GPU the 14 to 20 GB models fit fully in VRAM at a 32k default context; a 64k context on a 20 GB model may spill to CPU.
- CPU-only: generation speed is bounded by memory bandwidth, so sparse mixture-of-experts models (3B active of 30B) are the better fit for CPU use at a given quality level, at the cost of full-size RAM use.
- vLLM is a GPU-first, throughput-oriented server; for a single-user workstation without a large GPU, the llama.cpp-based servers are the practical choice.
- Ollama's 4k default context on machines under 24 GiB VRAM silently truncates agent prompts with many tool definitions; the context must be set explicitly.

### Gaps
- CPU-only throughput: no primary benchmark matched the target. Secondary blog figures seen in search snippets (UNVERIFIED): about 26 tokens/s for an 8B Q4_K_M model on 16 threads, and about 10.5 tokens/s for 13 to 14B Q4_K_M on a 16-core desktop CPU; no reliable 30B figure. Sources: [markaicode CPU benchmark](https://markaicode.com/benchmarks/tool-cpu-benchmark/), [insiderllm CPU-only guide](https://insiderllm.com/guides/cpu-only-llms-what-actually-works/). Measure on the actual machine with `llama-bench`.
- llama.cpp default port: the README as fetched states 9931, which differs from the long-standing 8080. UNVERIFIED; check `llama-server --help` on the installed build.
- llama.cpp has no semantic version; no build number was recorded. The README was truncated before the `/v1/responses` and `/v1/messages` sections, so their parameter support is UNVERIFIED.
- LM Studio's current version, default port and licence terms were not found on the pages read (its example uses `localhost:1234`). UNVERIFIED.
- vLLM documentation does not state hardware requirements on the pages read; the GPU-first characterisation is an inference.
- Memory required at runtime (weights plus context cache) is not published per model; download size is a lower bound only.
- No primary, comparable tool-calling accuracy benchmark for the listed models was retrieved.

## 7. Hosted model APIs: the shapes an application must support

### Takeaway
There are four wire shapes in practice: OpenAI Chat Completions (the lingua franca, also spoken by every local server), OpenAI Responses (typed items and events, recommended by its vendor for new work), the Anthropic Messages shape (content blocks), and Google's native shape (now the Interactions API, plus a beta OpenAI-compatible endpoint). They agree on JSON-Schema tool definitions and differ on message structure, how tool results are returned, where the structured-output schema goes, statefulness defaults and streaming event formats.

### Cited Findings

Chat Completions versus Responses
- "While Chat Completions remains supported, Responses is recommended for all new projects." "The Assistants API was officially sunset on August 26, 2026, and is no longer available." — [Migrate to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- Chat Completions takes `messages` and returns `choices[].message`; Responses takes typed input Items and returns an `output` array of Items; tool calls and results are separate Items, the result being a `function_call_output` "linked to the call with `call_id`". — [Migrate to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- Tool definitions: Chat Completions wraps them in a `function` object; Responses puts `name` and `parameters` at top level. Strictness: non-strict by default in Chat Completions; in Responses, omitting `strict` attempts strict mode. Structured output: `response_format` in Chat Completions, `text.format` in Responses. — [Migrate to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- State: Responses can chain with `previous_response_id`, and "Responses are stored by default for at least 30 days" unless `store: false`. Streaming: Chat Completions streams `delta` chunks; Responses streams typed events such as `response.output_text.delta`. Hosted tools and remote MCP are available only in Responses. — [Migrate to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses)

Messages shape
- Tools are defined with `name`, `description`, `input_schema`. The model answers with `stop_reason: "tool_use"` and one or more `tool_use` content blocks; the application replies with a `tool_result` block (keyed by `tool_use_id`) inside a user message. `tool_choice` can disable parallel tool use. Client tools run in the application; server tools run on the vendor's infrastructure; a connector can attach remote MCP servers. — [Tool use overview](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)
- Structured output: `output_config.format` with `type: "json_schema"`; `strict: true` on a tool guarantees schema-conforming arguments; status stable. Schema limits include no recursive schemas, no `oneOf`, no `not`, `additionalProperties` must be `false`, `minItems` only 0 or 1. First use of a schema adds latency while a grammar compiles; compiled grammars are cached for 24 hours. — [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

Google native shape and compatibility endpoint
- The current function-calling guide uses the Interactions API (`/v1beta/interactions`): tools are entries with `"type": "function"`, `name`, `description`, `parameters`; the model emits `function_call` steps and the application returns `function_result` steps; modes `auto`, `any`, `none`, `validated`; state by `previous_interaction_id` or full history; in stateless mode model steps including `signature` fields must be returned unchanged or the request fails with 400. "Tool declarations aren't stored with the interaction." — [Function calling guide](https://aistudio.google.com/docs/function-calling)
- OpenAI-compatible endpoint base URL `https://generativelanguage.googleapis.com/v1beta/openai/`; supports chat completions, streaming, function calling with `tools` and `tool_choice`, structured output, embeddings and `reasoning_effort`; "Support for the OpenAI libraries is still in beta". — [OpenAI compatibility](https://aistudio.google.com/docs/openai)

Vendor SDK versions (PyPI, 2026-12-08)
- `openai` 3.66.0, Apache-2.0, Python 3.10+, core dependencies anyio, httpx2, jiter, pydantic, sniffio, typing-extensions. — [PyPI openai JSON](https://pypi.org/pypi/openai/json)
- `anthropic` 2.18.0, Apache-2.0 per PyPI metadata, Python 3.10+. — [PyPI anthropic JSON](https://pypi.org/pypi/anthropic/json)
- `google-genai` 3.8.0, Apache-2.0, Python 3.11+. — [PyPI google-genai JSON](https://pypi.org/pypi/google-genai/json)

### Inferences
- Difference table for the report:

| Aspect | Chat Completions | Responses | Messages shape | Interactions shape |
|---|---|---|---|---|
| Conversation unit | `messages` with roles | typed input and output Items | messages with content blocks | steps |
| Tool definition | `{type:function, function:{name, parameters}}` | `{type:function, name, parameters}` | `{name, description, input_schema}` | `{type:function, name, parameters}` |
| Tool call in output | `message.tool_calls[]` | function-call Item | `tool_use` block | `function_call` step |
| Tool result back | `role:"tool"` message | `function_call_output` Item | `tool_result` block in user turn | `function_result` step |
| Structured output | `response_format` | `text.format` | `output_config.format` | not confirmed on page read |
| Server-side state | none (client resends) | optional, stored by default | none by default | optional, stored by default |
| Streaming | delta chunks | typed events | typed events (names not confirmed) | not confirmed |

- A provider-independent internal model should be "conversation of typed parts plus a list of JSON-Schema tools plus an optional output schema", translated at the edge. Chat Completions is the lowest common denominator; the other three carry reasoning or signature state that must be echoed back verbatim, which a lossy common format can break.
- To stay portable and private, the gateway should always send full history and set storage off (`store: false` or equivalent) instead of relying on server-side conversation state.
- JSON Schema support for strict modes is a subset that differs per vendor; schemas for tools and outputs should stay within the intersection (flat objects, required fields, enums, no recursion, `additionalProperties: false`).

### Gaps
- Streaming event names for the Messages shape (for example the event carrying partial tool-argument JSON) were not confirmed on a page read in this session. UNVERIFIED.
- Structured-output parameters and streaming format for the Interactions API were on a part of the page not read. UNVERIFIED.
- Whether the older `generateContent` endpoint remains supported alongside the Interactions API was not established.
- Other vendors' native APIs (for example Mistral, Cohere, xAI) were not researched; most are reachable through OpenAI-compatible endpoints according to the framework documentation in question 8, but that was not verified per vendor.

## 8. Gateway building blocks: LiteLLM, Pydantic AI, vendor SDKs, or a thin in-house adapter

### Takeaway
LiteLLM remains the most feature-complete gateway (routing, fallbacks, cost tracking, virtual keys, multiple API shapes) but it carries a heavy dependency set and suffered two supply-chain compromises in 2026 (March and October), the second of which also reached its official Docker images. Pydantic AI (v2 since June 2026) is a lighter typed abstraction with fallback and many providers but no built-in spend ledger; for a single-user application that mostly needs chat, tools and schema output across a local server and a few hosted providers, a thin adapter over the OpenAI-compatible protocol is sufficient.

### Cited Findings

LiteLLM
- Latest `litellm` is 1.113.0, uploaded 2026-12-08 22:14 UTC; licence MIT; `requires_python >=3.10,<3.16`; not yanked; no vulnerabilities listed against this release in PyPI metadata. — [PyPI litellm 1.113.0 JSON](https://pypi.org/pypi/litellm/1.113.0/json)
- Core (non-extra) dependencies include `openai`, `tiktoken`, `tokenizers`, `huggingface-hub`, `aiohttp`, `httpx[http2]`, `boto3`, `jinja2`, `click`, `pydantic`, `pydantic-settings`, `jsonschema`, `pyyaml`, `python-dotenv`. — [PyPI litellm JSON](https://pypi.org/pypi/litellm/json)
- Licence split: content under the `enterprise/` directory has its own licence; everything else is MIT. The README says enterprise features fall under the "LiteLLM Commercial License". — [LiteLLM LICENSE](https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE); [LiteLLM README](https://raw.githubusercontent.com/BerriAI/litellm/main/README.md)
- Two forms: a Python SDK ("a single, unified interface to call 100+ LLMs"; "Every response follows the OpenAI Chat Completions format, regardless of provider") and a self-hosted proxy ("Self-hosted LLM Gateway (Proxy) with virtual keys, cost tracking, and an admin UI"). Features: Router with retry, fallback and load balancing; per-key, team and user budgets; cost tracking; guardrails; an MCP gateway. — [LiteLLM docs](https://docs.litellm.ai/docs/)
- Proxy endpoints listed: `/chat/completions`, `/responses`, `/messages`, `/embeddings`, `/images`, `/audio`, `/batches`, `/rerank`, `/a2a`. — [LiteLLM README](https://raw.githubusercontent.com/BerriAI/litellm/main/README.md)
- Incident 1 (24 March 2026): PyPI versions 1.82.7 and 1.82.8 contained a credential stealer; "live on March 24, 2026 from 10:39 UTC for about 40 minutes before being quarantined by PyPI". The project believes the origin was the Trivy dependency in its CI security scanning; the attacker "bypassed official CI/CD workflows and uploaded malicious packages directly to PyPI". The payload harvested environment variables, SSH keys, cloud credentials, Kubernetes tokens and database passwords. Official Docker image users were not affected. — [LiteLLM security update, March 2026](https://docs.litellm.ai/blog/security-update-march-2026)
- Incident 2 (21 October 2026): `litellm==1.107.0` (all seven wheels) and Docker tags `v1.107.0`, `latest`, `main-latest`, `main-stable` "contained compiled malware which steals credentials and loads remote-code execution tools". PyPI exposure 11:39 to 13:23 UTC; Docker Hub 11:46 to 14:20 UTC. The attacker used developer credentials, including a GitHub organisation owner's, to disable branch protection and point the release workflow at a lookalike repository; initial access is unconfirmed. Advice: pin an explicit pre-incident version, rebuild environments, rotate all reachable secrets including provider keys and the database password. From `v1.111.0-dev.3` (15 November 2026) releases use keyless cosign signing. — [LiteLLM incident post, Oct 21 2026](https://docs.litellm.ai/blog/security-incident-oct-21-2026)
- Independent analysis of incident 2: the malicious files "run on every Python start, without an import"; the stealer also collected "the LiteLLM proxy database's provider keys"; about 49,000 downloads before removal; "the malicious artifacts were built, signed, and published by the legitimate pipeline"; version 1.107.0 is skipped permanently. — [StepSecurity analysis](https://www.stepsecurity.io/blog/litellm-1-107-0-compromised-pypi-backdoored-wheels-credential-stealer)
- The October post notes the release pipeline had already been "meaningfully hardened" after March (private release repository, trusted publishers, immutable Docker tags, signed images). — [LiteLLM incident post, Oct 21 2026](https://docs.litellm.ai/blog/security-incident-oct-21-2026)

Pydantic AI
- Latest `pydantic-ai` is 2.80.0, uploaded 2026-12-09 01:14 UTC; licence MIT; `requires_python >=3.11`. The metapackage installs `pydantic-ai-slim` with extras `anthropic, cli, evals, google, logfire, mcp, openai, web`; `pydantic-ai-slim` can be installed with only the extras needed. — [PyPI pydantic-ai 2.80.0 JSON](https://pypi.org/pypi/pydantic-ai/2.80.0/json); [PyPI pydantic-ai JSON](https://pypi.org/pypi/pydantic-ai/json)
- "Pydantic AI V1 was released in September 2025"; "the stable V2.0 was released on June 23, 2026". "We will not intentionally make breaking changes in minor releases." V1 gets security fixes for at least six months after V2. Features in a `beta` module may change. — [Pydantic AI version policy](https://pydantic.dev/docs/ai/version-policy/)
- Models are selected as `<provider>:<model>`; separate prefixes exist for `openai-chat:`, `openai-responses:` and `google-interactions:`. Local servers and gateways are reached through OpenAI-compatible providers (`ollama:`, `vllm:`, `openrouter:`, `litellm:`); `litellm:` means "a self-hosted gateway reached over HTTP, not through the `litellm` package". "If a model API is compatible with the OpenAI API, you do not need a custom model class." — [Pydantic AI models overview](https://pydantic.dev/docs/ai/models/overview/)
- Fallback: `ModelFallback` capability for agents and `FallbackModel` for direct use; falls back on `ModelAPIError` by default; validation errors re-prompt the same model and do not trigger fallback. "Feature support depends on the model and API you select, even when two services use the same API format." — [Pydantic AI models overview](https://pydantic.dev/docs/ai/models/overview/)

Vendor SDKs directly
- Versions and licences as listed in question 7 (`openai` 3.66.0, `anthropic` 2.18.0, `google-genai` 3.8.0); each has a small core dependency set built on `httpx2` and `pydantic`. — [PyPI openai JSON](https://pypi.org/pypi/openai/json); [PyPI anthropic JSON](https://pypi.org/pypi/anthropic/json); [PyPI google-genai JSON](https://pypi.org/pypi/google-genai/json)

### Inferences
- Trade-off summary:

| Option | Strengths | Costs and risks |
|---|---|---|
| LiteLLM SDK | Widest provider coverage; router, fallbacks; price table for cost tracking; multiple API shapes | Heavy core dependencies (cloud SDK, tokenizers, hub client); very fast release cadence (1.82 in March to 1.113 in December 2026); two malicious releases in one year |
| LiteLLM proxy | Central keys, budgets, spend, UI; any client speaks OpenAI to it | Another service and database to run; it concentrates every provider key in one place, which is exactly what the October payload targeted |
| Pydantic AI | Typed agents, tools, schema output; fallback; native support for all four wire shapes; slim install; explicit stability policy | High release cadence (80 minor versions in under six months); spend tracking and budgets are the application's job |
| Vendor SDKs direct | Full native features, smallest trust surface per provider | One adapter per shape to write and maintain |
| Thin in-house adapter over OpenAI-compatible HTTP | Minimal dependencies (one SDK or plain HTTP); works unchanged with all four local servers and with hosted OpenAI-compatible endpoints | Loses vendor-native features (caching controls, native structured output, server tools); one hosted compatibility layer is beta; `tool_choice` and schema support vary by backend |

- A thin adapter is sufficient when all of these hold: one user; a handful of configured models; needs limited to chat, tool calling, JSON-schema output and streaming; cost tracking can be done from the `usage` block of each response against a small local price table; no multi-tenant keys or budgets. Those conditions describe the target system.
- A reasonable layering is an internal interface with two adapters to start (OpenAI-compatible, and one native shape for the hosted vendor whose native features matter), with per-task routing held in application configuration and PostgreSQL. This keeps a later move to a framework or gateway a contained change.
- If LiteLLM is used at all, the 2026 incidents imply concrete controls: pin exact versions with hashes, never track `latest` Docker tags, verify signatures and digests, delay adoption of new releases, and run it without access to unrelated secrets. The March payload ran on interpreter start through a `.pth` file, so merely having the package installed in the application's environment exposed every environment variable.
- The same supply-chain reasoning applies, less acutely, to any fast-moving dependency in this layer; a smaller dependency set is itself a security control for an application that holds brokerage or financial credentials.

### Gaps
- LiteLLM proxy infrastructure requirements (PostgreSQL, Redis) are not stated on the pages read. UNVERIFIED.
- No documented breaking-change log for LiteLLM was read; "breaking-change history" rests only on release cadence, which is an inference.
- Pydantic AI's built-in usage accounting and its MCP client and server features were not read in this session. UNVERIFIED.
- Other maintained abstraction libraries (for example any-llm, aisuite, LangChain model wrappers) were not researched.
- Whether malicious code in either LiteLLM incident was ever present in a tagged source release was reported as "no" by the maintainers for both; this was not independently verified.

## 9. Data-sharing controls at hosted providers: retention, training, zero retention

### Takeaway
All three large API vendors state that paid API inputs and outputs are not used for training by default, and all retain something for abuse monitoring unless a zero-retention arrangement is in place; zero retention is contract- or approval-gated at two vendors and requires a different (enterprise cloud) product for a guarantee at the third. Stateful convenience features (stored responses, files, caches, hosted tools) are the usual way an application leaves the zero-retention envelope.

### Cited Findings

Vendor 1 (OpenAI API)
- "As of March 1, 2023, data sent to the OpenAI API is not used to train or improve OpenAI models" unless the customer opts in. Abuse monitoring logs are "retained for up to 30 days" unless law requires longer. — [Your data](https://developers.openai.com/api/docs/guides/your-data)
- Zero Data Retention and Modified Abuse Monitoring "are subject to prior approval by OpenAI and acceptance of additional requirements". Under Zero Data Retention `store` is always treated as `false` for `/v1/responses` and `/v1/chat/completions`. Not eligible: conversations, threads, vector stores, files, fine-tuning, evals, batches. — [Your data](https://developers.openai.com/api/docs/guides/your-data)
- Responses "are stored by default for at least 30 days" unless `store: false`. — [Migrate to Responses](https://developers.openai.com/api/docs/guides/migrate-to-responses)

Vendor 2 (Anthropic API)
- "By default, we will not use your inputs or outputs from our commercial products" for model training; exceptions are submitted feedback and explicit opt-in. — [Is my data used for model training?](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training)
- "We automatically delete inputs and outputs on our backend within 30 days of receipt or generation", with exceptions: longer-retention services the customer controls (e.g. a files API), content flagged for usage-policy violation (inputs and outputs up to 2 years, classifier scores up to 7 years), legal requirements, and feedback (5 years). — [How long do you store my organization's data?](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)
- The developer documentation words the default differently: "Conversation content (your prompts and Claude's outputs) is not retained by default; the exception is Covered Models, which require 30-day retention." It also states "Retained data is never used for model training without your express permission." — [API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)
- Zero retention: under the legacy arrangement the vendor "does not store customer prompts or responses at rest after the API response is returned"; requested through sales and enabled per organisation. Not covered: the console, batch processing (29-day retention), files API, code execution, the MCP connector, managed agents. Structured outputs are "Yes (qualified)": only the JSON schema is cached, up to 24 hours. Certain frontier models require 30-day retention and are excluded. Flagged content may still be retained up to 2 years. — [API and data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)

Vendor 3 (Google Gemini API)
- Terms effective 23 March 2026. Unpaid services: content is used "to provide, improve, and develop Google products", and "human reviewers may read, annotate, and process your API input and output"; "Do not submit sensitive, confidential, or personal information to the Unpaid Services." Paid services: prompts and responses are not used to improve products; "Google logs prompts and responses for a limited period of time" solely for abuse detection. Only paid services may be used to serve users in the EEA, Switzerland or the UK. — [Gemini API additional terms](https://aistudio.google.com/docs/terms)
- Zero retention on the developer API is achieved by avoiding features: grounding with search or maps stores data for 30 days with no opt-out; the Interactions API stores state by default (`store: false` to opt out); live session resumption keeps state up to 24 hours; uploaded files persist until deleted; explicit caches persist for their TTL. "If your workload requires guaranteed zero data retention or enterprise data processing agreements, use Vertex AI." — [Gemini API zero data retention](https://aistudio.google.com/docs/zdr.md.txt)

### Inferences
- For a single individual without an enterprise contract, formal zero retention is effectively unavailable at the first two vendors; the realistic controls are: use paid tiers only, turn off response storage, avoid stateful server features (files, hosted tools, batches, server-side conversation state), and route the most sensitive tasks to a local model.
- This is a second argument (besides portability) for the gateway to keep all conversation state locally and send full history on each call.
- A per-task sensitivity label in the routing layer ("local only", "hosted allowed") is the natural place to enforce this; the default for anything containing account identifiers or holdings should be local.
- The two wordings from vendor 2 (delete "within 30 days" versus "not retained by default") are not reconciled on the pages read; the conservative reading for planning is "up to 30 days".

### Gaps
- The exact abuse-monitoring retention period for vendor 3's paid tier is not on the terms or zero-retention pages. A search snippet from its usage-policies page gave "fifty-five (55) days"; that page was not fetched directly, so the figure is UNVERIFIED. See [Gemini API usage policies](https://ai.google.dev/gemini-api/docs/usage-policies).
- Eligibility criteria and minimum spend for zero-retention approval at vendors 1 and 2 are not published on the pages read.
- Data residency options were not researched.
- Other providers and aggregators (which add their own retention layer) were not researched.

## 10. Semantic retrieval: pgvector status

### Takeaway
pgvector reached 1.0.0 on 2026-12-08 (the day of this research), supports PostgreSQL 15 and later, and offers two approximate index types, HNSW and IVFFlat, alongside exact search by default. It is a sound PostgreSQL-native choice for optional vector search, with the caveat that 1.0.0 is hours old and changes defaults.

### Cited Findings
- 1.0.0 (2026-12-08): iterative index scans on by default for HNSW; default IVFFlat probes changed to sqrt(lists); async I/O and vacuum progress for indexes; SIMD performance gains; several HNSW, IVFFlat and parallel-build bug fixes; "dropped Postgres 13 and 14". — [pgvector CHANGELOG](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md)
- Preceding releases: 0.8.7 (2026-10-01, IVFFlat build buffer overflow fix), 0.8.6 (2026-07-29), 0.8.5 (2026-07-08), 0.8.4 (2026-06-30), 0.8.3 (2026-06-17, "possible HNSW index corruption during vacuuming" fixed), 0.8.2 (2026-02-25, buffer overflow in parallel HNSW builds fixed), 0.8.1 (2025-09-04). — [pgvector CHANGELOG](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md)
- Install instructions reference `v1.0.0`; "supports Postgres 15+"; Docker tags cover pg15 to pg19. — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)
- Types and limits: `vector` stores up to 16,000 dimensions and indexes up to 2,000; `halfvec` indexes up to 4,000; `bit` indexes up to 64,000; `sparsevec` indexes up to 1,000 non-zero elements. — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)
- "By default, pgvector performs exact nearest neighbor search, which provides perfect recall." — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)
- HNSW: "better query performance than IVFFlat (in terms of speed-recall tradeoff), but has slower build times and uses more memory"; no training step; parameters `m` (16), `ef_construction` (64), query `hnsw.ef_search` (40). IVFFlat: faster builds, lower memory, lower query performance; parameter `lists`; create after the table has data. — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)
- Distance operators: `<->` L2, `<#>` negative inner product, `<=>` cosine, `<+>` L1, `<~>` Hamming, `<%>` Jaccard. — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)
- "pgvector 1.0 enables iterative index scans by default for HNSW"; filtering guidance covers B-tree indexes on filter columns, partial indexes and partitioning. Hybrid search: "Use together with Postgres full-text search", combined by Reciprocal Rank Fusion or a cross-encoder. — [pgvector README](https://raw.githubusercontent.com/pgvector/pgvector/master/README.md)

### Inferences
- At single-user scale (tens to low hundreds of thousands of chunks), exact search with no vector index is often fast enough and gives perfect recall; an HNSW index can be added later without schema change.
- Embedding models with more than 2,000 dimensions need `halfvec` or dimension reduction to be indexable; choosing an embedding size of 2,000 or fewer avoids that.
- Given that 1.0.0 was published the same day and changes two defaults, and that the 0.8.x line needed six corrective releases in 2026 including index-corruption and buffer-overflow fixes, pinning 0.8.7 and moving to 1.0.x after a patch release is the cautious path.
- Keeping vectors in the same PostgreSQL database as the source rows allows retrieved content to carry provenance and trust labels, which supports the untrusted-content handling in question 5.

### Gaps
- The licence is not named in the README text read. pgvector has historically been under the PostgreSQL License; UNVERIFIED in this session.
- No benchmark figures were retrieved for the target hardware.
- Alternative PostgreSQL vector extensions were not researched.
