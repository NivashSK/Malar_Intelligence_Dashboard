"""Verify read-only SQL Server MCP server tools and write-blocking guard."""

import json
import sql_mcp_server as srv


def main() -> None:
    print("1) verify_connection:")
    info = srv.verify_connection()
    print(json.dumps(info, indent=2))
    assert info["connected"] is True
    assert info["read_only_enforced"] is True

    print("\n2) list_tables (top 10):")
    tbls = srv.list_tables(limit=10)
    for t in tbls["tables"]:
        print(f"  {t['schema_name']}.{t['table_name']}: {t['approx_rows']} rows ({t['reserved_mb']} MB)")

    print("\n3) describe_table('med_bill_hdr'):")
    desc = srv.describe_table("med_bill_hdr")
    print(f"  {desc['column_count']} cols, {len(desc['indexes'])} indexes, {desc['stats']['approx_rows']} rows")

    print("\n4) query_readonly test:")
    q = srv.query_readonly("SELECT TOP 3 * FROM dbo.med_location")
    print(f"  returned {q['row_count']} rows, cols={q['columns']}")

    print("\n5) Read-only guard negative tests:")
    blocked_queries = [
        "DELETE FROM med_bill_hdr",
        "UPDATE med_bill_hdr SET mbh_net_amt = 0",
        "DROP TABLE med_bill_hdr",
        "INSERT INTO med_location VALUES (1)",
        "SELECT 1; DROP TABLE foo",
        "SELECT * INTO tmp_tbl FROM med_location",
        "EXEC sp_who2",
    ]
    for bad in blocked_queries:
        try:
            srv.query_readonly(bad)
            raise AssertionError(f"FAILED TO BLOCK: {bad}")
        except ValueError as e:
            print(f"  BLOCKED OK: {bad!r} -> {e}")

    print("\nALL MCP SERVER CHECKS PASSED!")


if __name__ == "__main__":
    main()
