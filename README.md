# Basic usage - launches Claude Code interactively
`./claude-bedrock.sh`

# Pass arguments to Claude Code
`./claude-bedrock.sh --help`

`./claude-bedrock.sh "fix the bug in main.py"`

`./claude-bedrock.sh --model claude-sonnet-4 "explain this code"`

# Override environment variables for this run
`AWS_REGION=us-west-2 ./claude-bedrock.sh`

`ANTHROPIC_MODEL=us.anthropic.claude-3-7-sonnet-20250219-v1:0 ./claude-bedrock.sh`

# Optional: Make it globally available
To use the script from anywhere, you can:

Move it to your PATH:
`bashsudo mv claude-bedrock.sh /usr/local/bin/claude-bedrock`

`sudo chmod +x /usr/local/bin/claude-bedrock`

Or create an alias in your ~/.bashrc or ~/.zshrc:

`bashalias claude-bedrock='/path/to/your/claude-bedrock.sh'`