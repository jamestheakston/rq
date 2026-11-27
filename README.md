# rq

A modern, fast, developer-friendly CLI HTTP client — a better alternative to `curl`.

[GitHub Repository](https://github.com/jamestheakston/rq)

## Features

- **Ergonomic shorthand syntax** for JSON bodies, query params, and headers
- **Pretty-printed JSON responses** with syntax highlighting
- **Environment profiles** for managing multiple API endpoints
- **Saved requests** for quick replay
- **Request history** with easy replay
- **Auth helpers** (Bearer, Basic)
- **Curl export** for dry-run mode
- **Configurable timeouts** and output options

## Installation

### Quick install (recommended)

```bash
# Clone the repository
git clone https://github.com/jamestheakston/rq.git
cd rq

# Run the install script
./install.sh
```

The install script will:
- Install dependencies (typer, httpx, rich)
- Optionally add `rq` to `/usr/local/bin` for system-wide access

### Manual install

```bash
# Clone the repository
git clone https://github.com/jamestheakston/rq.git
cd rq

# Install dependencies
pip3 install typer httpx rich

# Make the wrapper executable
chmod +x rq

# Create a symlink in your PATH (e.g., /usr/local/bin)
sudo ln -s $(pwd)/rq /usr/local/bin/rq

# Now you can run it from anywhere
rq --help
```

<img src="assets/promos/add_rq_path.png" alt="Add rq to PATH" width="800">

### Run directly without installation

```bash
# Clone the repository
git clone https://github.com/jamestheakston/rq.git
cd rq

# Install dependencies
pip3 install typer httpx rich

# Run directly with Python
python3 rq.py --help
```

After installation, you can run `rq` from anywhere:

<img src="assets/promos/rq_done.png" alt="rq installed and working" width="550">

## Usage

### Basic GET request

```bash
rq https://api.github.com/users/octocat
```

### POST with JSON shorthand

Auto-casts types: `true`/`false` become booleans, numbers become integers/floats, quoted strings remain strings.

```bash
rq POST https://httpbin.org/post name="John Doe" age=30 active=true
```

### Query parameters

Use `==` for URL query parameters:

```bash
rq GET https://httpbin.org/get page==1 limit==10
```

### Headers

Use `Header:Value` syntax:

```bash
rq GET https://httpbin.org/headers User-Agent:rq/1.0 X-Custom-Header:value
```

### Raw JSON values

Use `:=` for raw JSON (nested objects, arrays):

```bash
rq POST https://httpbin.org/post tags:='["a","b","c"]' metadata:='{"key":"value"}'
```

### Authentication

Bearer token:

```bash
rq GET https://api.example.com/protected --bearer YOUR_TOKEN
```

Basic auth:

```bash
rq GET https://api.example.com/protected --basic user:password
```

### Curl export

Print the equivalent curl command instead of executing:

```bash
rq POST https://httpbin.org/post name=test --curl
```

### Verbose mode

Show request and response headers:

```bash
rq GET https://httpbin.org/get -v
```

### Save output to file

```bash
rq GET https://api.github.com/repos/octocat/hello-world -o response.json
```

### Raw output

Disable pretty-printing (useful for piping to `jq`):

```bash
rq GET https://api.github.com/users/octocat --raw | jq '.name'
```

### Timeout

Set custom timeout (default 15s):

```bash
rq GET https://slow-api.example.com/data --timeout 30
```

## Environment Profiles

Create and manage profiles for different environments:

```bash
# Add a profile
rq env add staging --base-url https://staging.api.example.com --header Authorization:Bearer dev_token

# List profiles
rq env list

# Use a profile
rq env use staging

# Make requests using the active profile's base URL
rq GET /users
rq POST /users name="Alice" role=admin

# Remove a profile
rq env remove staging
```

### Profile variables

Use variables in requests:

```bash
# Add a profile with variables
rq env add prod --base-url https://api.example.com --variable token=prod123

# Use variables in URLs or items
rq GET /users?token={{token}}
rq POST /users Authorization:Bearer {{token}} name="Bob"
```

## Saved Requests

Save frequently-used requests for quick replay:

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

## Request History

View and replay recent requests:

```bash
# View history
rq history

# Replay a request by index
rq replay 0
```

### GitHub Sync

Sync your request history to GitHub Gists for backup and access across devices:

```bash
# Login to GitHub (requires a personal access token with gist scope)
rq login

# Check account status
rq account

# Logout
rq logout

# Manually sync history
rq sync
```

History is automatically synced to a private GitHub Gist after each request when logged in.

## Shorthand Syntax Reference

| Syntax | Meaning | Example |
|--------|---------|---------|
| `key=value` | JSON body field (auto-cast) | `name="John" age=30 active=true` |
| `key:=json` | Raw JSON value | `tags:='["a","b"]'` |
| `key==value` | URL query parameter | `page==1 limit==10` |
| `Header:Value` | HTTP header | `Authorization:Bearer token` |

## Configuration

Configuration is stored in `~/.config/rq/`:

- `config.json` - Profiles and settings
- `history.json` - Last 50 requests
- `saved.json` - Saved named requests

## License

MIT
