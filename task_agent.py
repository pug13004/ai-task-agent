import json
import requests
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

OLLAMA_URL = "http://localhost:11434"
MODEL = "llama3.2:3b"
MEMORY_FILE = Path(__file__).parent / "memory.json"


class TaskAgent:
    def __init__(self):
        self.memory = self._load_memory()
        self.system_prompt = """You are a helpful task automation assistant. 
You help users with:
- Drafting professional emails
- Creating reminders and tasks
- Summarizing text
- Answering questions

Be concise and practical. Format outputs clearly."""

    def _load_memory(self) -> Dict:
        """Load stored tasks and reminders."""
        if MEMORY_FILE.exists():
            with open(MEMORY_FILE, "r") as f:
                return json.load(f)
        return {"reminders": [], "tasks": []}

    def _save_memory(self):
        """Save tasks and reminders."""
        with open(MEMORY_FILE, "w") as f:
            json.dump(self.memory, f, indent=2)

    def _call_llm(self, prompt: str, system: Optional[str] = None) -> str:
        """Call Ollama LLM."""
        system = system or self.system_prompt
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ],
                "stream": False
            }
        )
        response.raise_for_status()
        return response.json()["message"]["content"]

    def draft_email(
        self,
        recipient: str,
        subject: str,
        purpose: str,
        tone: str = "professional"
    ) -> str:
        """Draft an email based on parameters."""
        prompt = f"""Draft a {tone} email with:
- To: {recipient}
- Subject: {subject}
- Purpose: {purpose}

Write the complete email body. Be concise and clear."""

        email_body = self._call_llm(prompt)
        
        email = f"""To: {recipient}
Subject: {subject}

{email_body}"""
        
        return email

    def create_reminder(self, task: str, due: str, notes: str = "") -> str:
        """Create a reminder."""
        reminder = {
            "id": len(self.memory["reminders"]) + 1,
            "task": task,
            "due": due,
            "notes": notes,
            "created": datetime.now().isoformat(),
            "completed": False
        }
        
        self.memory["reminders"].append(reminder)
        self._save_memory()
        
        return f"[OK] Reminder created (ID: {reminder['id']})\n   Task: {task}\n   Due: {due}\n   Notes: {notes or 'None'}"

    def create_task(self, title: str, priority: str = "medium") -> str:
        """Create a task."""
        task = {
            "id": len(self.memory["tasks"]) + 1,
            "title": title,
            "priority": priority,
            "created": datetime.now().isoformat(),
            "completed": False
        }
        
        self.memory["tasks"].append(task)
        self._save_memory()
        
        return f"[OK] Task created (ID: {task['id']})\n   Title: {title}\n   Priority: {priority}"

    def summarize_text(self, text: str, max_length: int = 3) -> str:
        """Summarize text into bullet points."""
        prompt = f"""Summarize the following text into {max_length} concise bullet points:

{text}"""

        summary = self._call_llm(prompt)
        return f"[SUMMARY]\n{summary}"

    def answer_question(self, question: str) -> str:
        """Answer a general question."""
        answer = self._call_llm(question)
        return f"[ANSWER] {answer}"

    def list_reminders(self) -> str:
        """List all reminders."""
        if not self.memory["reminders"]:
            return "No reminders found."
        
        result = "[REMINDERS]\n"
        for r in self.memory["reminders"]:
            status = "[x]" if r["completed"] else "[ ]"
            result += f"  {status} [{r['id']}] {r['task']} - Due: {r['due']}\n"
        return result

    def list_tasks(self) -> str:
        """List all tasks."""
        if not self.memory["tasks"]:
            return "No tasks found."
        
        result = "[TASKS]\n"
        for t in self.memory["tasks"]:
            status = "[x]" if t["completed"] else "[ ]"
            result += f"  {status} [{t['id']}] {t['title']} ({t['priority']})\n"
        return result

    def complete_task(self, task_id: int, task_type: str = "task") -> str:
        """Mark a task as completed."""
        if task_type == "reminder":
            items = self.memory["reminders"]
        else:
            items = self.memory["tasks"]
        
        for item in items:
            if item["id"] == task_id:
                item["completed"] = True
                self._save_memory()
                return f"[OK] Marked {task_type} {task_id} as completed!"
        
        return f"[ERROR] {task_type.title()} {task_id} not found."

    def process_command(self, command: str) -> str:
        """Process a user command."""
        parts = command.strip().split()
        if not parts:
            return "Please enter a command."
        
        cmd = parts[0].lower()
        args = " ".join(parts[1:])
        
        if cmd == "email":
            return self._handle_email(args)
        elif cmd == "reminder":
            return self._handle_reminder(args)
        elif cmd == "task":
            return self._handle_task(args)
        elif cmd == "summarize":
            return self._handle_summarize(args)
        elif cmd == "ask":
            return self.answer_question(args)
        elif cmd == "list":
            if "reminder" in args:
                return self.list_reminders()
            return self.list_tasks()
        elif cmd == "done":
            try:
                task_id = int(args.split()[0])
                task_type = "reminder" if "reminder" in args else "task"
                return self.complete_task(task_id, task_type)
            except:
                return "Usage: done <id> [task/reminder]"
        elif cmd == "help":
            return self._show_help()
        else:
            return self.answer_question(command)

    def _handle_email(self, args: str) -> str:
        """Handle email drafting command."""
        prompt = f"""Extract email details from this request and draft the email:

{args}

Format as:
To: <email>
Subject: <subject>
Body: <body>"""

        return self._call_llm(prompt, "You extract email details and draft professional emails.")

    def _handle_reminder(self, args: str) -> str:
        """Handle reminder creation."""
        parts = args.split("|")
        task = parts[0].strip()
        due = parts[1].strip() if len(parts) > 1 else "unspecified"
        notes = parts[2].strip() if len(parts) > 2 else ""
        
        return self.create_reminder(task, due, notes)

    def _handle_task(self, args: str) -> str:
        """Handle task creation."""
        parts = args.split("|")
        title = parts[0].strip()
        priority = parts[1].strip() if len(parts) > 1 else "medium"
        
        return self.create_task(title, priority)

    def _handle_summarize(self, args: str) -> str:
        """Handle text summarization."""
        if args.startswith("\"") or args.startswith("'"):
            return self.summarize_text(args.strip('"\''))
        
        prompt = f"The user wants to summarize: {args}. Ask them for the text to summarize."
        return self._call_llm(prompt)

    def _show_help(self) -> str:
        """Show help message."""
        return """[HELP] Available Commands:

  email <recipient> | <subject> | <purpose>  - Draft an email
  reminder <task> | <due> | <notes>          - Create a reminder
  task <title> | <priority>                  - Create a task
  summarize <text>                           - Summarize text
  ask <question>                             - Answer a question
  list [reminders/tasks]                     - List items
  done <id> [task/reminder]                  - Mark as complete
  help                                        - Show this help

Example:
  email john@company.com | Project Update | Monthly progress report
  reminder Call client | Tomorrow 2pm | Discuss timeline
  task Review code | high
"""


def main():
    print("[AI] Task Automation Agent")
    print("=" * 40)
    print(f"Model: {MODEL}")
    print("Type 'help' for commands, 'quit' to exit\n")
    
    agent = TaskAgent()
    
    while True:
        try:
            command = input("You: ").strip()
            if command.lower() in ["quit", "exit", "q"]:
                print("Goodbye!")
                break
            
            if not command:
                continue
            
            result = agent.process_command(command)
            print(f"\n{result}\n")
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"\nError: {e}\n")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        agent = TaskAgent()
        command = " ".join(sys.argv[1:])
        print(f"You: {command}\n")
        result = agent.process_command(command)
        print(result)
    else:
        main()
