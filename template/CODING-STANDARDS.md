# Coding Standards

Reviewers judge every PR against these. A standard a linter can check goes in the linter instead.

- **Everything is built as a deep module:** a small interface hiding a lot of behavior.
- **All tests use the interface, not the implementation:** they check what callers can see, so changing the internals doesn't break them.
