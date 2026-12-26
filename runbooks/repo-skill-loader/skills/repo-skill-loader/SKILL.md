---
name: repo-skill-loader
description: Locate, inspect, install, and use skills or tools from GitHub repositories already cloned locally. Use whenever I ask to use, install, find, or activate a skill from a cloned repository.
---

# Repo Skill Loader

## Objective
When I ask you to use a skill or tool from a GitHub repository I've cloned, locate it, make it accessible, and use it with minimal unnecessary work.

## Workflow

### 1. Locate the repository
- Search the current project and common local directories for the repository.
- Check existing Git repositories before searching broadly.
- Search for SKILL.md, README.md, package.json, pyproject.toml, and relevant configuration files.
- Identify the exact repository and its absolute path.
- If multiple matches exist, ask me which one to use.

### 2. Inspect its capabilities
- Read the README and relevant documentation.
- Locate all available skills and entrypoints.
- Identify dependencies, installation requirements, environment variables, and external services.
- Determine whether it is a skill, CLI, MCP server, library, or standalone application.
- Avoid unnecessary installation if it can be used directly.

### 3. Make it accessible
Choose the fastest supported approach:

1. If the skill is already discoverable, use it directly.
2. If it is not discoverable, install or link it into the agent's supported skills directory.
3. If it is a CLI, configure access to its executable.
4. If it is an MCP server, configure it using the supported MCP setup.
5. If it is a library, integrate it into the existing project when appropriate.

Preserve the original repository.

Never duplicate an entire repository unnecessarily.

### 4. Resolve access issues
If access fails:
- Check the repository's absolute path.
- Check filesystem permissions.
- Check GitHub authentication if the repository is private.
- Check dependencies and environment configuration.
- Check the agent's skill discovery conventions.
- Identify the exact cause and resolve it where possible.

Do not claim successful installation without verifying it.

### 5. Activate and use
- Read the complete relevant SKILL.md.
- Follow its instructions.
- Load any required reference files.
- Use the repository's actual tools and scripts rather than recreating their functionality.
- Avoid unnecessary explanations or setup steps.

### 6. Remember the installation
Once successfully configured:
- Record the repository path.
- Record the installed skill location.
- Record its invocation name.
- Record any dependencies or configuration requirements.
- Avoid repeating installation work in future sessions.

## Important rules
- Optimize for speed and minimal setup.
- Do not clone a repository that already exists locally.
- Do not reinstall working dependencies.
- Do not modify the original repository unless explicitly authorized.
- Do not create duplicate skills.
- Do not invent commands or installation procedures.
- Inspect documentation before executing installation commands.
- Ask before destructive changes, elevated permissions, or paid services.
- If the repository cannot be accessed, explain precisely why.

## Final response
Keep the report concise:

- Repository located.
- Skill/tool identified.
- Installation or access method.
- Verification result.
- How to invoke it.
- Any remaining blockers.

The goal is to make an existing cloned repository usable as quickly as possible, without making me manually locate files or explain its structure.