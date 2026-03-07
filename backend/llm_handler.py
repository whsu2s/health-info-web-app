"""
LLM Handler for intent classification and conversational responses.
Uses OpenAI API (GPT-4o-mini) for fast inference.

UPDATED: Switched from HuggingFace to OpenAI API for faster responses
"""

import os
import json
import re
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class HealthAssistant:
    def __init__(self, model_name="gpt-4o-mini"):
        """
        Initialize the OpenAI client for health-related conversations.
        Uses GPT-4o-mini for fast, cost-effective inference.
        
        Note: If you want to use gpt-4o or gpt-4-turbo instead, 
        change model_name parameter.
        """
        # Get API key from environment
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY not found in environment. "
                "Please create a .env file with: OPENAI_API_KEY=your-key-here"
            )
        
        self.client = OpenAI(api_key=api_key)
        self.model_name = model_name
        
        print(f"✓ OpenAI client initialized with model: {model_name}")
        
        # Conversation history per session (session_id -> messages)
        self.conversations = {}
    
    def classify_intent(self, user_input: str) -> dict:
        """
        Classify if the input is:
        1. Direct health keyword (e.g., "高血壓", "失眠") -> search immediately
        2. Conversational/unclear -> engage in dialogue
        
        Returns:
        {
            "action": "search" | "chat",
            "keywords": ["keyword1", "keyword2"] if action == "search",
            "response": "LLM response" if action == "chat"
        }
        """
        
        # System prompt for intent classification
        system_prompt = """你是一個健康諮詢助手。分析使用者的輸入，判斷應該：
1. 直接搜尋文章（如果是明確的健康關鍵字或症狀，如：高血壓、失眠、腹脹、頭痛）
2. 進行對話（如果是問句、描述症狀、或需要澄清的內容）

請以JSON格式回應：
{
    "action": "search" 或 "chat",
    "keywords": ["關鍵字1", "關鍵字2"] (只在action為search時提供),
    "response": "你的回應" (只在action為chat時提供)
}

規則：
- 如果輸入是1-3個詞的健康相關名詞（疾病、症狀、器官），選擇 "search"
- 如果輸入是完整句子、問題、或模糊描述，選擇 "chat" 並引導使用者
- 在對話中，如果你認為已經理解使用者需求，可以在回應中建議具體關鍵字

只返回JSON，不要其他文字。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"使用者輸入：{user_input}"}
                ],
                temperature=0.3,
                max_tokens=512,
                response_format={"type": "json_object"}  # Force JSON response
            )
            
            result_text = response.choices[0].message.content
            
            # Parse JSON response
            try:
                result = json.loads(result_text)
                return result
            except json.JSONDecodeError:
                # Fallback parsing
                json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                    return result
                else:
                    return {
                        "action": "chat",
                        "response": "抱歉，我需要更多資訊來幫助你。你能告訴我具體想了解哪方面的健康資訊嗎？"
                    }
                    
        except Exception as e:
            print(f"Error in classify_intent: {e}")
            # Fallback: treat as chat
            return {
                "action": "chat",
                "response": "抱歉，我遇到了一些技術問題。請試著直接輸入健康關鍵字，例如：高血壓、失眠、腹脹等。"
            }
    
    def chat(self, user_input: str, session_id: str = "default") -> str:
        """
        Have a conversation with the user to understand their needs.
        """
        # Initialize conversation if new session
        if session_id not in self.conversations:
            self.conversations[session_id] = []
        
        # Add user message
        self.conversations[session_id].append({
            "role": "user",
            "content": user_input
        })
        
        # System prompt for chat mode
        system_prompt = """你是一個友善的健康諮詢助手，幫助使用者找到康健雜誌的相關文章。

你的任務：
1. 理解使用者的健康需求或困擾
2. 透過友善對話，引導使用者說出具體症狀或健康主題
3. 當你理解了使用者需求後，建議1-3個具體的搜尋關鍵字

例如：
- 使用者：「我最近晚上都睡不好」→ 你：「了解，睡眠問題確實困擾。是入睡困難、容易醒來，還是睡眠品質不佳呢？我可以幫你搜尋「失眠」、「睡眠障礙」相關文章。」
- 使用者：「肚子常常不舒服」→ 你：「肚子不舒服有很多可能，是脹氣、疼痛還是消化不良呢？可以試試搜尋「腹脹」、「消化」、「腸胃」相關文章。」

保持簡短、友善、專業。回應長度控制在100字以內。"""
        
        # Build messages for API call
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.conversations[session_id])
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                temperature=0.7,
                max_tokens=256
            )
            
            assistant_message = response.choices[0].message.content
            
            # Add assistant response to history
            self.conversations[session_id].append({
                "role": "assistant",
                "content": assistant_message
            })
            
            # Keep conversation history manageable (last 10 messages)
            if len(self.conversations[session_id]) > 10:
                self.conversations[session_id] = self.conversations[session_id][-10:]
            
            return assistant_message
            
        except Exception as e:
            print(f"Error in chat: {e}")
            # Remove the user message we just added since we couldn't process it
            if self.conversations[session_id]:
                self.conversations[session_id].pop()
            return "抱歉，我遇到了一些技術問題。請試著直接輸入健康關鍵字，例如：高血壓、失眠、腹脹等。"
    
    def extract_keywords_from_conversation(self, session_id: str = "default") -> list:
        """
        Extract health keywords from the conversation history.
        """
        if session_id not in self.conversations or not self.conversations[session_id]:
            return []
        
        # Get conversation context
        conv_text = "\n".join([
            f"{msg['role']}: {msg['content']}" 
            for msg in self.conversations[session_id]
        ])
        
        system_prompt = """從對話中提取1-3個最相關的健康搜尋關鍵字。
只返回JSON格式：{"keywords": ["關鍵字1", "關鍵字2"]}
不要其他文字。"""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"對話內容：\n{conv_text}\n\n請提取關鍵字："}
                ],
                temperature=0.3,
                max_tokens=128,
                response_format={"type": "json_object"}
            )
            
            result_text = response.choices[0].message.content
            result = json.loads(result_text)
            return result.get("keywords", [])
            
        except Exception as e:
            print(f"Error in extract_keywords: {e}")
            return []
    
    def clear_session(self, session_id: str = "default"):
        """Clear conversation history for a session."""
        if session_id in self.conversations:
            del self.conversations[session_id]


# Singleton instance
_assistant = None

def get_assistant():
    """Get or create the HealthAssistant instance."""
    global _assistant
    if _assistant is None:
        _assistant = HealthAssistant()
    return _assistant