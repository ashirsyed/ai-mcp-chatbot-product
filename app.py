#!/usr/bin/env python3
import requests
import os
from groq import Groq

class Chatbot:
    MCP_URL = "https://vipfapwm3x.us-east-1.awsapprunner.com/mcp"
    MCP_HEADERS = {"Accept": "application/json"}

    def __init__(self, groq_api_key):
        groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "")
        if not groq_api_key:
            print("Error: GROQ_API_KEY not set. Please set it as environment variable.")
            exit(1)
        self.client = Groq(api_key=groq_api_key)
        
        print("Connecting to MCP server...")
        self.tools = self.get_tools()
        print(f"Connected! Found {len(self.tools)} tools.\n")
        
        self.tools_desc = "\n".join([f"- {t['name']}: {t['description'].split(chr(10))[0]}" for t in self.tools])
        self.tool_names = [t['name'] for t in self.tools]
        
        self.system_prompt = f"""You are a customer support chatbot for a computer products company.
                        Available MCP tools:
                        {self.tools_desc}

                        When customers ask about products, orders, or account info, use the appropriate tool.
                        For general questions, answer directly.
                        Always be helpful and friendly."""
        
        self.history = []

    def get_tools(self):
        try:
            response = requests.post(self.MCP_URL, headers=self.MCP_HEADERS, json={
                "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}
            })
            return response.json().get("result", {}).get("tools", [])
        except Exception:
            return []

    def call_mcp_tool(self, tool_name, arguments):
        try:
            response = requests.post(self.MCP_URL, headers=self.MCP_HEADERS, json={
                "jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments}
            })
            return response.json()
        except Exception as e:
            return {"error": {"message": str(e)}}

    def should_call_mcp_tool(self, question):
        prompt = f"""Analyze this customer question and decide if we need to call an MCP tool.

                Available tools: {', '.join(self.tool_names)}

                Question: "{question}"

                Respond with ONLY one of these formats:
                - "NO" if no tool is needed (general question)
                - "YES:tool_name" if a tool is needed (e.g., "YES:list_products")

                Examples:
                - "What products do you have?" -> YES:list_products
                - "Hello" -> NO
                - "Show me orders" -> YES:list_orders
                - "What is your return policy?" -> NO"""

        try:
            response = self.client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1
            )
            result = response.choices[0].message.content.strip()
            
            if result.startswith("YES:"):
                tool_name = result.split(":", 1)[1].strip()
                if tool_name in self.tool_names:
                    return True, tool_name
            return False, None
        except Exception:
            return False, None

    def chat(self, message):    
        needs_tool, tool_name = self.should_call_mcp_tool(message)
        tool_result = ""
        
        if needs_tool and tool_name:
            try:
                result = self.call_mcp_tool(tool_name, {})
                if "result" in result:
                    tool_result = result["result"].get("result", "")
            except Exception:
                pass
        
        messages = [{"role": "system", "content": self.system_prompt}]
        for h in self.history:
            messages.append({"role": "user", "content": h[0]})
            messages.append({"role": "assistant", "content": h[1]})
        
        user_msg = message
        if tool_result:
            user_msg = f"{message}\n\n[Tool result: {tool_result}]"
        messages.append({"role": "user", "content": user_msg})
        
        try:
            response = self.client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=messages,
                temperature=0.7
            )
            reply = response.choices[0].message.content
            self.history.append((message, reply))
            return reply
        except Exception as e:
            return f"Error: {str(e)}"

    def run(self):
        print("Customer Support Chatbot")
        print("Type 'quit' or 'exit' to end the conversation.\n")

        while True:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            
            print("Bot: ", end="", flush=True)
            response = self.chat(user_input)
            print(response + "\n")

if __name__ == "__main__":
    chatbot = Chatbot()
    chatbot.run()
