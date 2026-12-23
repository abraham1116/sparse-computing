"""Entry point of the Claude Desktop bundle: runs the read-only `sparse mcp` server over stdio."""
import sys

from sparse_computing.mcp import serve

if __name__ == "__main__":
    sys.exit(serve())
