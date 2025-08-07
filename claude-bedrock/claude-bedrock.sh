#!/bin/bash

# Claude Code AWS Bedrock Launch Script
# This script sets up the environment and launches Claude Code with AWS Bedrock

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Configuration - Modify these variables as needed
AWS_REGION_DEFAULT="us-east-1"
ANTHROPIC_MODEL_DEFAULT="us.anthropic.claude-sonnet-4-20250514-v1:0"
ANTHROPIC_FAST_MODEL_DEFAULT="us.anthropic.claude-3-5-haiku-20241022-v1:0"

# Check if AWS CLI is available
if ! command -v aws &> /dev/null; then
    print_warning "AWS CLI not found. Make sure you have AWS credentials configured via environment variables."
fi

# Check if claude command is available
if ! command -v claude &> /dev/null; then
    print_error "Claude Code not found. Please install Claude Code first."
    exit 1
fi

print_status "Setting up Claude Code with AWS Bedrock..."

# Set AWS region (use environment variable if set, otherwise use default)
export AWS_REGION="${AWS_REGION:-$AWS_REGION_DEFAULT}"
print_status "Using AWS region: $AWS_REGION"

# Enable Bedrock
export CLAUDE_CODE_USE_BEDROCK=1
print_status "Enabled Bedrock integration"

# Set Anthropic models (use environment variables if set, otherwise use defaults)
export ANTHROPIC_MODEL="${ANTHROPIC_MODEL:-$ANTHROPIC_MODEL_DEFAULT}"
export ANTHROPIC_FAST_MODEL="${ANTHROPIC_FAST_MODEL:-$ANTHROPIC_FAST_MODEL_DEFAULT}"
print_status "Primary model: $ANTHROPIC_MODEL"
print_status "Fast model: $ANTHROPIC_FAST_MODEL"

# Disable prompt caching initially (remove this line after enabling with AWS support)
export DISABLE_PROMPT_CACHING=1
print_warning "Prompt caching is disabled. Contact AWS support to enable it for cost savings."

# Check for AWS credentials
if [[ -z "$AWS_ACCESS_KEY_ID" && -z "$AWS_PROFILE" ]]; then
    print_warning "No AWS credentials detected in environment variables."
    print_warning "Make sure you have:"
    print_warning "  - AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY set, OR"
    print_warning "  - AWS_PROFILE set with configured profile, OR"
    print_warning "  - AWS CLI configured with 'aws configure'"
fi

# Verify AWS credentials work
if command -v aws &> /dev/null; then
    print_status "Testing AWS credentials..."
    if aws sts get-caller-identity &> /dev/null; then
        print_status "AWS credentials are valid"
    else
        print_error "AWS credentials test failed. Please check your configuration."
        exit 1
    fi
fi

# Show environment summary
echo
print_status "Environment Summary:"
echo "  AWS_REGION: $AWS_REGION"
echo "  CLAUDE_CODE_USE_BEDROCK: $CLAUDE_CODE_USE_BEDROCK"
echo "  ANTHROPIC_MODEL: $ANTHROPIC_MODEL"
echo "  ANTHROPIC_FAST_MODEL: $ANTHROPIC_FAST_MODEL"
echo "  DISABLE_PROMPT_CACHING: $DISABLE_PROMPT_CACHING"
echo

# Launch Claude Code with any arguments passed to the script
print_status "Launching Claude Code..."
exec claude "$@"