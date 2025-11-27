import asyncio
import os
import sys
from typing import Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

class FundingAgent:
    def __init__(self):
        self.openai = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.exit_stack = AsyncExitStack()
        self.sessions = {} # tool_name -> session
        self.tools_map = {} # tool_name -> session

    async def connect_to_server(self, name: str, script_path: str):
        """Connects to a local MCP server running via python script."""
        server_params = StdioServerParameters(
            command="python",
            args=[script_path],
            env=os.environ.copy()
        )
        
        # Determine strict path for Windows/Linux compatibility
        # We assume the script is relative to current working directory
        
        stdio_transport = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        session = await self.exit_stack.enter_async_context(
            ClientSession(stdio_transport, stdio_transport)
        )
        await session.initialize()
        
        # Discovery: List tools and map them
        tools = await session.list_tools()
        print(f"🔌 Connected to {name}. Found {len(tools.tools)} tools.")
        
        for tool in tools.tools:
            self.tools_map[tool.name] = session
            print(f"   - {tool.name}: {tool.description[:50]}...")
            
        return session

    async def run_loop(self, user_instruction: str):
        """Main ReAct loop."""
        messages = [
            {"role": "system", "content": "You are an autonomous Funding Agent. "
             "You have access to tools to browse the web, scan for funding, fill forms, and send emails. "
             "Use them to achieve the user's goal. "
             "Always verify data before filling forms. "
             "Always draft emails before sending."}
        ]
        
        messages.append({"role": "user", "content": user_instruction})

        print(f"\n🎯 Goal: {user_instruction}\n")

        # Basic Loop Limit to prevent infinite costs
        for step in range(10):
            # 1. Get available tool definitions for the LLM
            tools_schema = []
            for tool_name, session in self.tools_map.items():
                # We need to re-fetch definitions or cache them. 
                # For simplicity, we just fetch list and manually build schema if needed,
                # but better to query list_tools again or cache the 'tool' objects.
                # Here we do a quick fetch:
                remote_tools = await session.list_tools()
                for t in remote_tools.tools:
                    if t.name == tool_name:
                        tools_schema.append({
                            "type": "function",
                            "function": {
                                "name": t.name,
                                "description": t.description,
                                "parameters": t.inputSchema
                            }
                        })
                        break

            # 2. Call LLM
            response = await self.openai.chat.completions.create(
                model="gpt-4o",
                messages=messages,
                tools=tools_schema
            )

            msg = response.choices[0].message
            messages.append(msg)

            if not msg.tool_calls:
                print(f"🤖 Agent: {msg.content}")
                break

            # 3. Execute Tools
            for tool_call in msg.tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments)
                
                print(f"🛠️ Executing: {fn_name}({str(fn_args)[:100]}...)")
                
                if fn_name in self.tools_map:
                    session = self.tools_map[fn_name]
                    try:
                        result = await session.call_tool(fn_name, arguments=fn_args)
                        
                        # MCP returns a list of content blocks (text or image)
                        # We extract text for the LLM
                        tool_output = "".join([c.text for c in result.content if c.type == 'text'])
                        
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_output
                        })
                        print(f"   ✅ Result: {tool_output[:100]}...")
                    except Exception as e:
                        print(f"   ❌ Error: {e}")
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": f"Error executing tool: {e}"
                        })
                else:
                    print(f"   ❌ Tool {fn_name} not found.")

    async def cleanup(self):
        await self.exit_stack.aclose()

async def main():
    agent = FundingAgent()
    try:
        # Assume servers are in a 'servers' folder relative to this script
        # Adjust paths based on where you run this script from
        server_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "servers")
        
        await agent.connect_to_server("Browser", os.path.join(server_dir, "funding_browser.py"))
        await agent.connect_to_server("Comms", os.path.join(server_dir, "comms_service.py"))
        
        # Example Workflow
        await agent.run_loop(
            "Go to 'https://www.ycombinator.com/apply' and scan for funding keywords. "
            "If it looks promising, draft an email to 'partner@startup.com' summarizing it. "
            "Then try to fill a mock application form with name='John Doe' and company='AI Agent Co'."
        )
        
    finally:
        await agent.cleanup()

if __name__ == "__main__":
    import json # Ensure json is imported for the main block
    asyncio.run(main())