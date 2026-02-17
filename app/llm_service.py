import ollama


def generate_fix(issue, files, similar_fixes):

    prompt = f"""
You are a senior software engineer.

ISSUE:
Title: {issue.title}
Body: {issue.body}

FILES CHANGED:
{files}

SIMILAR FIXES:
{similar_fixes}

TASK:
1. Identify root cause
2. Suggest exact fix
3. Provide code changes
4. Explain solution
5. Reference similar fixes if useful
"""

    response = ollama.chat(
        model="llama3:8b",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response["message"]["content"]
