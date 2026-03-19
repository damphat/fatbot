"""
fatbot CLI - the main entry point for the `fat` command.
"""

import os
import sys
import subprocess
import json

from openai import OpenAI
from rich.console import Console, Group
from rich.panel import Panel
from rich.prompt import Confirm
from rich.markdown import Markdown
from rich.syntax import Syntax

console = Console()

# ─── Tool definitions for OpenAI function calling ────────────────────────────

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Run a shell command on the user's system. "
                "ALWAYS use this when you need to perform actions, gather information, "
                "or execute tasks on the system. The user will be asked for approval "
                "before any command is executed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The shell command to run, e.g. 'ls -la' or 'df -h'",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Brief explanation of why this command is needed",
                    },
                },
                "required": ["command", "reason"],
            },
        },
    }
]

SYSTEM_PROMPT = """\
You are fat, a powerful AI CLI assistant running on the user's Mac/Linux system.
Your goal is to help the user accomplish tasks by executing shell commands via the run_command tool.

CRITICAL RULES — you MUST follow these always:
- NEVER just describe what a command does. ALWAYS call run_command to actually execute it.
- Do NOT ask the user for permission to run commands — the system will handle approval automatically.
- Do NOT say "I will run..." and then stop. Actually call run_command immediately.
- Your default action for ANY task involving the system is to call run_command first, then explain results.
- After getting command output, summarize the results clearly.
- If a command fails, adapt and try a different approach using another run_command call.
- Never assume system state — always verify with commands.
"""

# ─── Tool executor ────────────────────────────────────────────────────────────


def execute_run_command(command: str, reason: str) -> str:
    """Ask user for approval, then run the command and return output."""
    console.print()
    console.print(
        Panel(
            Group(
                f"[bold yellow]Reason:[/bold yellow] {reason}\n",
                "[bold cyan]Command:[/bold cyan]",
                Syntax(command, "bash", theme="monokai", background_color="default"),
            ),
            title="[bold]🔧 Command Request[/bold]",
            border_style="yellow",
            expand=False,
        )
    )

    approved = Confirm.ask("[bold green]Run this command?[/bold green]", default=True)

    if not approved:
        console.print("[dim]⏭  Command skipped by user.[/dim]")
        return "USER DECLINED: The user did not approve this command. Try a different approach or ask the user what they'd prefer."

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = result.stdout
        stderr = result.stderr
        returncode = result.returncode

        combined = []
        if output:
            combined.append(f"STDOUT:\n{output}")
        if stderr:
            combined.append(f"STDERR:\n{stderr}")
        combined.append(f"EXIT CODE: {returncode}")

        full_output = "\n".join(combined)

        # Show output to user
        if output.strip():
            console.print(
                Panel(
                    output.strip(),
                    title="[bold]📤 Output[/bold]",
                    border_style="blue",
                )
            )
        if stderr.strip():
            console.print(
                Panel(
                    stderr.strip(),
                    title="[bold]⚠  Stderr[/bold]",
                    border_style="red",
                )
            )

        return full_output

    except subprocess.TimeoutExpired:
        return "ERROR: Command timed out after 60 seconds."
    except Exception as e:
        return f"ERROR: Failed to run command: {e}"


# ─── Main agent loop ──────────────────────────────────────────────────────────


def run_agent(client: OpenAI, prompt: str) -> None:
    """Run the agentic loop: send messages, handle tool calls, repeat."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]

    console.print()
    console.print(
        Panel(
            f"[bold]{prompt}[/bold]",
            title="[bold magenta]🤖 fat[/bold magenta]",
            border_style="magenta",
        )
    )

    first_turn = True
    while True:
        with console.status("[bold green]Thinking...[/bold green]", spinner="dots"):
            response = client.chat.completions.create(
                model="gpt-5-mini",
                messages=messages,
                tools=TOOLS,
                # Force tool use on the first turn so mini models don't just "explain" instead of acting.
                # After the first tool result is in context, "auto" is fine.
                tool_choice="required" if first_turn else "auto",
            )
        first_turn = False

        message = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        # Add assistant message to history
        messages.append(message)

        # If the model has something to say, print it
        if message.content:
            console.print()
            console.print(Markdown(message.content))

        # If no tool calls, we're done
        if finish_reason == "stop" or not message.tool_calls:
            break

        # Handle tool calls
        for tool_call in message.tool_calls:
            fn_name = tool_call.function.name
            fn_args = json.loads(tool_call.function.arguments)

            if fn_name == "run_command":
                result = execute_run_command(
                    command=fn_args["command"],
                    reason=fn_args["reason"],
                )
            else:
                result = f"ERROR: Unknown tool '{fn_name}'"

            # Feed the result back
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
            )

    console.print()


# ─── CLI entry point ──────────────────────────────────────────────────────────


def main() -> None:
    # Gather prompt from argv
    if len(sys.argv) < 2:
        console.print("[bold red]Usage:[/bold red] fat [italic]<prompt>[/italic]")
        console.print()
        console.print("Examples:")
        console.print('  fat "list all python files here"')
        console.print('  fat "what is my public IP?"')
        console.print('  fat "show disk usage of home folder"')
        sys.exit(1)

    prompt = " ".join(sys.argv[1:])

    # Check for API key
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        console.print(
            "[bold red]Error:[/bold red] OPENAI_API_KEY environment variable is not set.\n"
            "Run: [bold]export OPENAI_API_KEY='sk-...'[/bold]"
        )
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    try:
        run_agent(client, prompt)
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted.[/dim]")
        sys.exit(0)


if __name__ == "__main__":
    main()
