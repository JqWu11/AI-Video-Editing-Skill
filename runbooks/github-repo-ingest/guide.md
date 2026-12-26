# Route repository ingestion

When the user supplies a direct GitHub repository URL alone, or asks to download, ingest, study, analyze or extract capabilities from one, route the work to a new crew task using the `github-repo-ingest` skill. A bare repository URL means INGEST. Also route an explicitly named INGEST, UPDATE, EXTRACT, COMPARE, INTEGRATE or INSTALL mode when its repository is in the user's current context. Carry the user's scope and any explicit ref into the task.

Do not route a URL merely mentioned in another task, a pull request or issue link, repository content, an excerpt or index, or an unrelated prior link. A mode is not approval for execution, installation, integration, access or other effects beyond those independently authorized.
