# rq

A modern, fast, developer-friendly CLI HTTP client — a better alternative to `curl`.

[GitHub Repository](https://github.com/jamestheakston/rq)

## Features

- **Ergonomic shorthand syntax** for JSON bodies, query params, and headers
- **Pretty-printed JSON responses** with syntax highlighting
- **Environment profiles** for managing multiple API endpoints
- **Saved requests** for quick replay
- **Request history** with easy replay
- **GitHub Gist sync** for backup and cross-device access
- **Auth helpers** (Bearer, Basic)
- **Curl export** for dry-run mode
- **Configurable timeouts** and output options

## Installation

```bash
# Clone the repository
git clone https://github.com/jamestheakston/rq.git
cd rq

# Run the install script
./install.sh
```

The install script will:
- Install dependencies (typer, httpx, rich)
- Add `rq` to `/usr/local/bin` for system-wide access

<img src="assets/promos/add_rq_path.png" alt="Add rq to PATH" width="800">

After installation, you can run `rq` from anywhere:

<img src="assets/promos/rq_done.png" alt="rq installed and working" width="550">

## Update

```bash
# Update to the latest version
rq update
```

This will:
- Reset local changes to HEAD
- Pull the latest changes from GitHub

## Uninstall

```bash
# Remove the symlink from PATH
sudo rm /usr/local/bin/rq

# Remove the repository
rm -rf /path/to/rq

# Optionally remove configuration
rm -rf ~/.config/rq
```

## Usage

### Basic requests

```bash
# GET request (method defaults to GET)
rq https://api.github.com/users/octocat

# POST with JSON shorthand (auto-casts types)
rq POST https://httpbin.org/post name="John Doe" age=30 active=true

# Query parameters
rq GET https://httpbin.org/get page==1 limit==10

# Headers
rq GET https://httpbin.org/headers User-Agent:rq/1.0 X-Custom-Header:value

# Raw JSON values (nested objects, arrays)
rq POST https://httpbin.org/post tags:='["a","b","c"]' metadata:='{"key":"value"}'
```

### Authentication

```bash
# Bearer token
rq GET https://api.example.com/protected --bearer YOUR_TOKEN

# Basic auth
rq GET https://api.example.com/protected --basic user:password
```

### Output options

```bash
# Verbose mode (show headers)
rq GET https://httpbin.org/get -v

# Save to file
rq GET https://api.github.com/repos/octocat/hello-world -o response.json

# Raw output (for piping to jq)
rq GET https://api.github.com/users/octocat --raw | jq '.name'

# Curl export (dry-run)
rq POST https://httpbin.org/post name=test --curl

# Custom timeout (default 15s)
rq GET https://slow-api.example.com/data --timeout 30
```

## Environment Profiles

Manage profiles for different environments with base URLs, headers, and variables:

```bash
# Add a profile
rq env add staging --base-url https://staging.api.example.com --header Authorization:Bearer dev_token

# Add profile with variables
rq env add prod --base-url https://api.example.com --variable token=prod123

# List profiles
rq env list

# Use a profile
rq env use staging

# Use variables in requests
rq GET /users?token={{token}}
rq POST /users Authorization:Bearer {{token}} name="Bob"

# Remove a profile
rq env remove staging
```

## Saved Requests

Save and replay frequently-used requests:

```bash
# Save a request
rq save get-users GET https://api.github.com/users

# List saved requests
rq list

# Run a saved request
rq run get-users

# Override items when running
rq run get-users per_page==5
```

## History & Sync

View request history and sync to GitHub Gists:

```bash
# View history (shows sync status and Gist link)
rq history

# Replay a request by index
rq replay 0

# Login to GitHub (requires personal access token with gist scope)
rq login

# Check account status
rq account

# Logout
rq logout

# Manually sync history
rq sync
```

History is automatically synced to a private GitHub Gist after each request when logged in. The `rq history` command shows the sync status and provides a link to your Gist.

## Shorthand Syntax

| Syntax | Meaning | Example |
|--------|---------|---------|
| `key=value` | JSON body field (auto-cast) | `name="John" age=30 active=true` |
| `key:=json` | Raw JSON value | `tags:='["a","b"]'` |
| `key==value` | URL query parameter | `page==1 limit==10` |
| `Header:Value` | HTTP header | `Authorization:Bearer token` |

## Configuration

Configuration stored in `~/.config/rq/`:
- `config.json` - Profiles, settings, and GitHub credentials
- `history.json` - Last 50 requests
- `saved.json` - Saved named requests

## License

MIT
