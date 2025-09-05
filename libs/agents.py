import os
import time
from typing import List, Sequence
from dotenv import load_dotenv

from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.messages import BaseAgentEvent, BaseChatMessage
from autogen_agentchat.teams import SelectorGroupChat
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.models.ollama import OllamaChatCompletionClient
from autogen_core.models import ModelFamily

from libs.tools import apply_patch, vector_search

load_dotenv()

model_client = OpenAIChatCompletionClient(
  model="gpt-4.1-mini",
)

# model_client = OllamaChatCompletionClient(
#   model="llama3"
# )

# planning agent need access to knowledge on available agents and their description. simplified version is enough.
planning_agent = AssistantAgent(
    "PlanningAgent",
    description="An agent for planning tasks",
    model_client=model_client,
    system_message="""
Based on github issues detail provided to you:
    1. Generate a problem statement of the issue
    2. Generate a plan, complete with task and agents required to perform the task
    3. usually, start with searching the vector db for code snippet, then generate code to fix the code snippet. After that, review the code patch. 
    and then let SummaryAgent summarize the workflow. 

    e.g: User need help with AssertionError. Str was passed instead of in. So we need to search the codebase and patch a fix with test
    TASK:AGENT
    1. search chromadb for relevant code snippet: RAGAgent
    2. write patch to code snippet: CodeWritingAgent
    3. review code: CodeReviewingAgent
    4. if pass code review, pass to git op: GitOperationAgent
    5. if fail code review, rewrite patch: CodeWritingAgent
    6. summarize agents workflow, and return findings and key action to user: SummaryAgent

    These are the list of available agents. Only create plan based on these agents:
    RAGAgent - An agent for fetching relevance code snippet from vector db.
    CodeWritingAgent - An agent for writing code and write test to fix bug.
    CodeReviewingAgent - An agent for reviewing code to written to fix bug.
    GitOperationAgent - An agent for performing git operation to remote version control service like git commit, git push etc. i.e github.\
    SummaryAgent - An agent for summarizing the agents text message for final output.
"""
)

rag_agent = AssistantAgent(
    "RAGAgent",
    description="An agent for fetching relevance code snippet from vector db.",
    model_client=model_client,
    tools=[vector_search],
    system_message="""
Generate a relevant query string for the vector_search tool, and retrieve relevant code snippets from a vector database given a bug description or a specific function name or file and transfer the code snippet to the next agent.
"""
)

code_writing_agent = AssistantAgent(
    "CodeWritingAgent",
    description="An agent for writing code and write test to fix bug.",
    model_client=model_client,
    tools=[apply_patch],
    system_message="""
You write Python test and code that resolves the bug based on the plan, issue details, and retrieved context. Ensure correctness and minimal side effects. Pass the code update/patch to the next agent.
"""
)

code_reviewing_agent = AssistantAgent(
    "CodeReviewingAgent",
    description="An agent for reviewing code to written to fix bug.",
    model_client=model_client,
    system_message="""
You review the proposed code fix. Check for correctness, adherence to best practices, and potential side effects. Suggest improvements if necessary. When done and no more fix needed from code writing agent, transfer to SummaryAgent.
"""
)

git_operation_agent = AssistantAgent(
    "GitOperationAgent",
    description="An agent for performing git operation to remote version control service like git commit, git push etc. i.e github",
    model_client=model_client,
    system_message="""
You perform Git operations such as creating branches, committing changes, pushing code, and opening pull requests on GitHub.
"""
)

summary_agent = AssistantAgent(
    "SummaryAgent",
    description="An agent for summarizing the agents text message for final output",
    model_client=model_client,
    system_message="""
You summarize the text message of all the agents, and send final message for user.
"""
)
