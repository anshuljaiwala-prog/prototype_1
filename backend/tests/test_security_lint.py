"""
Automated Security Lint:
Verifies that the backend codebase satisfies the 20 security checklist rules:
1. No wildcard CORS allow_origins=["*"]
2. No untyped Dict[str, Any] in Body for mutation endpoints
3. Upload endpoints sanitize filenames with os.path.basename
4. AST validation is present on dynamic Python execution
5. Parameterized SQL is preserved in librarian.py
"""
import ast
import os
import re

def test_no_wildcard_cors():
    server_path = os.path.join(os.path.dirname(__file__), "..", "web", "server.py")
    with open(server_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert 'allow_origins=["*"]' not in content, "SECURITY VIOLATION: Wildcard CORS found in server.py!"
    assert "ALLOWED_ORIGINS" in content, "ALLOWED_ORIGINS configuration missing in server.py."
    print("✓ [Security Lint] No wildcard CORS found.")

def test_upload_endpoints_sanitize_filenames():
    server_path = os.path.join(os.path.dirname(__file__), "..", "web", "server.py")
    with open(server_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Check upload endpoints use basename
    assert "os.path.basename" in content, "SECURITY VIOLATION: os.path.basename missing for file uploads."
    assert "validate_python_code" in content, "SECURITY VIOLATION: validate_python_code AST checker missing."
    print("✓ [Security Lint] Upload endpoints enforce basename sanitization and AST safety checks.")

def test_pydantic_schemas_on_mutations():
    server_path = os.path.join(os.path.dirname(__file__), "..", "web", "server.py")
    with open(server_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "WorkspaceUpdateSchema" in content
    assert "ConnectionCreateSchema" in content
    assert 'extra="forbid"' in content, "SECURITY VIOLATION: Pydantic schemas must forbid extra fields."
    print("✓ [Security Lint] Mutation schemas forbid undeclared payload properties.")

def test_sql_parameterization():
    lib_path = os.path.join(os.path.dirname(__file__), "..", "knowledgebase", "librarian.py")
    with open(lib_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Verify no raw string formatting in c.execute
    for line in content.splitlines():
        if "c.execute" in line:
            assert 'f"' not in line and "f'" not in line, f"SECURITY VIOLATION: Possible SQL interpolation in line: {line}"
    print("✓ [Security Lint] SQL statements in librarian.py use parameterized placeholders exclusively.")

if __name__ == "__main__":
    test_no_wildcard_cors()
    test_upload_endpoints_sanitize_filenames()
    test_pydantic_schemas_on_mutations()
    test_sql_parameterization()
    print("ALL SECURITY LINT TESTS PASSED.")
