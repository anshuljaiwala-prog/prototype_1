# Security & Engineering Guardrails for Vibe Coding

To keep the platform secure while coding at high speed:

1. **CORS Restrictions**:
   - Never use `allow_origins=["*"]`.
   - Maintain explicit origin allowlists (`localhost:5173`, `127.0.0.1:5173`).

2. **No Arbitrary Body Ingress**:
   - Never use untyped `payload: Dict[str, Any] = Body(...)` on mutation endpoints.
   - Always define strict Pydantic schemas with `model_config = ConfigDict(extra="forbid")`.

3. **Safe File Uploads**:
   - Always sanitize uploaded file names using `os.path.basename()`.
   - Validate extensions against an allowlist (`.py`, `.json`).
   - Run an AST safety check (`ast.parse`) before executing or dynamically loading uploaded Python modules.

4. **Secrets & Environment**:
   - Never commit raw API keys or `.env` files.
   - Keep `.gitignore` updated with credential paths.

5. **Sanitized Error Handling**:
   - Never return raw python tracebacks or system paths to HTTP callers.
   - Return clean generic error messages; write full stack traces only to server logs.
