# Security

- **Fictional data only.** PennyPerfect Payments, its agents and merchants are made up. No real people, no card numbers,
  no bank numbers. Emails use `example.com`.
- **Secrets** (Taskade webhook token, StarRocks password) live in a local `.env` file that is gitignored.
  `.env.example` lists the names only. Settings never print secret values.
- **Secret scanning** runs before every commit (pre-commit + gitleaks) and on every push (CI). A finding fails the build.
- **Least privilege:** the StarRocks export uses a read-only user on localhost. Taskade agents only get the tools they
  need, and any outbound email or correction needs an admin approval.
- Found a problem? Open a GitHub issue (do not include secrets).
