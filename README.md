# fatbot 🤖

A modern Python CLI AI assistant powered by OpenAI. Just type `fat <prompt>` and it will fulfill your request — including running system commands (with your approval).

## Installation

```bash
uv tool install .
```

Or for development:

```bash
uv sync
uv run fat "your prompt here"
```

## Setup

Export your OpenAI API key:

```bash
export OPENAI_API_KEY="sk-..."
```

## Usage

```bash
fat "list all python files in current directory"
fat "what is my public IP address?"
fat "show disk usage of my home folder"
fat "find files larger than 100MB"
```

## How it works

1. You type `fat <prompt>`
2. The AI reasons about your request
3. If it needs to run a command, it shows you the command and asks for approval
4. After your approval (y/n), it runs the command and feeds the output back to the AI
5. The AI continues until your task is complete

## Safety

- **No command runs without your explicit approval**
- You see exactly what command will be run before it executes
- You can reject any command and the AI will try an alternative approach
