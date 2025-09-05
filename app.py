import gradio as gr

from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.messages import BaseAgentEvent, BaseChatMessage
from autogen_agentchat.teams import SelectorGroupChat
from autogen_agentchat.ui import Console
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.models.ollama import OllamaChatCompletionClient
from autogen_core.models import ModelFamily

from libs.agents import (
  planning_agent,
  rag_agent,
  code_writing_agent,
  code_reviewing_agent,
  git_operation_agent,
)

from libs.tools import get_issue_body

load_dotenv()

model_client = OpenAIChatCompletionClient(
  model="gpt-4.1-mini",
)

# model_client = OllamaChatCompletionClient(
#   model="llama3"
# )

async def handle_issue(issue: int, repo: str) -> list:
  text_mention_termination = TextMentionTermination("Model failed to select a speaker after 3, using the previous speaker.")
  max_messages_termination = MaxMessageTermination(max_messages=25)
  termination = text_mention_termination | max_messages_termination

  selector_prompt = """Select an agent to perform task.

      First agent to be selected is PlanningAgent, and PlanningAgent need to be called once only. Then based on the proposed plan by PlanningAgent in [Task]:[Agent] format,
      select the necessary agent to perform planned task.

      {history}

      Read the above conversation, then select an agent from {participants} to perform the next task.
      Make sure the planner agent has assigned tasks before other agents start working.
      Only select one agent.

      When CodeReviewingAgent decided no more fix needed from CodeWritingAgent, transfer to SummaryAgent and then respond with TERMINATE
    """

  team = SelectorGroupChat(
      [planning_agent, rag_agent, code_writing_agent, code_reviewing_agent, git_operation_agent],
      model_client=model_client,
      termination_condition=termination,
      selector_prompt=selector_prompt,
      allow_repeated_speaker=True,
  )

  task = get_issue_body(int(issue), repo) 
  chat_history = []
  logs = []

  def agents_running_text(source):
     agents_text = {
        "PlanningAgent": "Thinking...",
        "RAGAgent": "Retrieving code from database...",
        "CodeWritingAgent": "Fixing issue, writing code...",
        "CodeReviewingAgent": "Reviewing code...",
        "GitOperationAgent": "Performing git operation...",
     }

     return agents_text[source]

  async for resp in team.run_stream(task=task): 
      if hasattr(resp, "source") and resp.source != "user":
        if isinstance(resp.content, list):
            text_content = "\n".join(
                getattr(item, "content", str(item)) for item in resp.content
            )
        else:
            text_content = getattr(resp.content, "content", str(resp.content))

        logs.append({"role": "assistant", "content": text_content})

        # print("========================================")
        # print("xxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        # print(resp.source)
        # print("xxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        # print(text_content)
        # print("========================================")

      # final message
      if not hasattr(resp, "source"): 
        logs.append({"role": "assistant", "content": resp.stop_reason})

        final_chat_msg = resp.messages[-1].to_text() if isinstance(resp.messages[-1], BaseChatMessage) else ""
        chat_history = [{"role": "assistant", "content": final_chat_msg }]
      else:
        if len(chat_history) == 2:
          chat_history[1] = {"role": "assistant", "content": agents_running_text(resp.source)}
        elif resp.source == "user":
          chat_history.append({"role": "user", "content": resp.content})
        else:    
          chat_history.append({"role": "assistant", "content": agents_running_text(resp.source)})

      yield chat_history, logs

# def main_app(): 
with gr.Blocks() as ui:

    gr.Markdown("# PatchPal Bug Fixer")
        
    with gr.Row():
      with gr.Column(scale=2):
        with gr.Row():
            output_box = gr.Chatbot([], label="Agent Conversation", type="messages")
        with gr.Row():
            with gr.Column():
              issue_number_input = gr.Textbox(
                  label="Enter GitHub Issue Number (e.g., #123)",
              )              
            with gr.Column():
              repo_name_input = gr.Textbox(
                  label="Enter Repo Name (e.g., django/django)",
              )
            with gr.Column():
              submit_btn = gr.Button("Fix Bug")
      with gr.Column(scale=1):
        agent_log = gr.Chatbot([], label="Agents Logs", type="messages")

    def clear_input(evt_data: gr.EventData):
      return "", ""

    gr.on(
      triggers=[issue_number_input.submit, repo_name_input.submit, submit_btn.click],
      fn=handle_issue,
      inputs=[issue_number_input, repo_name_input],
      outputs=[output_box, agent_log],
    ).then(clear_input, outputs=[issue_number_input, repo_name_input])

    ui.launch(server_name="0.0.0.0", share=True)

if __name__ == "__main__":
    try: 
        ui.launch(server_name="0.0.0.0", share=True)
    except Exception as e:
        print(f"Failed to run app: {e}")
      

