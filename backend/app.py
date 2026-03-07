from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from get_articles import search_commonhealth, extract_commonhealth_article
# ============================================================
# UPDATED: Import LLM handler and chat logger
from llm_handler import get_assistant
from chat_logger import get_logger
# ============================================================

app = FastAPI()

# Allow frontend to connect during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # you can restrict later
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# NEW: Request model for chat endpoint
class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"

# NEW: Request model for feedback endpoint
class FeedbackRequest(BaseModel):
    session_id: str
    feedback_id: str
    feedback_type: str  # "good" or "bad"
    keywords: list
    comment: Optional[str] = None
# ============================================================


# ============================================================
# NEW: Unified endpoint that handles both chat and search
@app.post("/api/chat")
def api_chat(request: ChatRequest):
    """
    Smart endpoint that:
    1. Uses LLM to classify user intent
    2. If direct keyword -> search articles
    3. If conversational -> engage in dialogue
    4. Can extract keywords from conversation when ready
    
    UPDATED: Now logs all interactions
    """
    try:
        assistant = get_assistant()
        logger = get_logger()  # NEW: Get logger instance
        
        user_input = request.message.strip()
        session_id = request.session_id
        
        # Classify intent using LLM
        classification = assistant.classify_intent(user_input)
        
        if classification["action"] == "search":
            # Direct search mode
            keywords = classification.get("keywords", [user_input])
            
            # Search for each keyword and combine results
            all_results = []
            for keyword in keywords[:2]:  # Limit to 2 keywords to avoid too many results
                urls = search_commonhealth(keyword, top_k=3)
                for item in urls:
                    url = item.get("url")
                    article_data = extract_commonhealth_article(url)
                    if article_data:
                        # Add URL to article data for logging
                        article_data["url"] = url
                        all_results.append(article_data)
            
            # Remove duplicates based on title
            seen_titles = set()
            unique_results = []
            for article in all_results:
                if article["title"] not in seen_titles:
                    seen_titles.add(article["title"])
                    unique_results.append(article)
            
            # NEW: Log the search
            feedback_id = logger.log_search(
                session_id=session_id,
                user_query=user_input,
                keywords=keywords,
                num_results=len(unique_results),
                articles=unique_results
            )
            
            return {
                "type": "articles",
                "articles": unique_results[:5],  # Limit to top 5
                "keywords": keywords,
                "message": f"為你找到關於「{', '.join(keywords)}」的文章：",
                "feedback_id": feedback_id  # NEW: Return feedback ID for UI
            }
        
        else:
            # Chat mode - engage in conversation
            response = assistant.chat(user_input, session_id)
            
            # NEW: Log the chat interaction
            logger.log_chat_message(
                session_id=session_id,
                user_message=user_input,
                assistant_response=response,
                intent_action="chat"
            )
            
            return {
                "type": "chat",
                "message": response,
                "session_id": session_id
            }
    
    except Exception as e:
        return {
            "type": "error",
            "error": str(e)
        }
# ============================================================


# ============================================================
# NEW: Endpoint to manually trigger search from conversation
@app.post("/api/search_from_conversation")
def api_search_from_conversation(request: ChatRequest):
    """
    Extract keywords from conversation history and search.
    """
    try:
        assistant = get_assistant()
        logger = get_logger()
        
        keywords = assistant.extract_keywords_from_conversation(request.session_id)
        
        if not keywords:
            return {
                "type": "error",
                "error": "無法從對話中提取關鍵字"
            }
        
        # Search using extracted keywords
        all_results = []
        for keyword in keywords[:2]:
            urls = search_commonhealth(keyword, top_k=3)
            for item in urls:
                url = item.get("url")
                article_data = extract_commonhealth_article(url)
                if article_data:
                    article_data["url"] = url
                    all_results.append(article_data)
        
        # Remove duplicates
        seen_titles = set()
        unique_results = []
        for article in all_results:
            if article["title"] not in seen_titles:
                seen_titles.add(article["title"])
                unique_results.append(article)
        
        # Log the search
        feedback_id = logger.log_search(
            session_id=request.session_id,
            user_query="[從對話中提取]",
            keywords=keywords,
            num_results=len(unique_results),
            articles=unique_results
        )
        
        return {
            "type": "articles",
            "articles": unique_results[:5],
            "keywords": keywords,
            "message": f"根據我們的對話，為你搜尋「{', '.join(keywords)}」相關文章：",
            "feedback_id": feedback_id
        }
    
    except Exception as e:
        return {
            "type": "error",
            "error": str(e)
        }
# ============================================================


# ============================================================
# NEW: Endpoint to submit user feedback on search results
@app.post("/api/feedback")
def api_feedback(request: FeedbackRequest):
    """
    Submit user feedback (good/bad) on search results.
    
    Request body:
    {
        "session_id": "session_123",
        "feedback_id": "session_123_2024-03-05T...",
        "feedback_type": "good" or "bad",
        "keywords": ["keyword1", "keyword2"],
        "comment": "optional comment"
    }
    """
    try:
        logger = get_logger()
        
        logger.log_feedback(
            session_id=request.session_id,
            feedback_id=request.feedback_id,
            feedback_type=request.feedback_type,
            keywords=request.keywords,
            comment=request.comment
        )
        
        return {
            "status": "success",
            "message": f"感謝你的回饋！({request.feedback_type})"
        }
    
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }
# ============================================================


# ============================================================
# NEW: Endpoint to get session history
@app.get("/api/session/{session_id}")
def api_get_session(session_id: str):
    """
    Get full history for a specific session.
    """
    try:
        logger = get_logger()
        history = logger.get_session_history(session_id)
        
        return {
            "session_id": session_id,
            "history": history
        }
    
    except Exception as e:
        return {
            "error": str(e)
        }
# ============================================================


# ============================================================
# NEW: Endpoint to get feedback statistics
@app.get("/api/stats/feedback")
def api_feedback_stats():
    """
    Get statistics on user feedback.
    """
    try:
        logger = get_logger()
        stats = logger.get_feedback_stats()
        
        return stats
    
    except Exception as e:
        return {
            "error": str(e)
        }
# ============================================================


# ============================================================
# NEW: Endpoint to get all sessions
@app.get("/api/sessions")
def api_get_all_sessions():
    """
    Get list of all session IDs.
    """
    try:
        logger = get_logger()
        sessions = logger.get_all_sessions()
        
        return {
            "sessions": sessions,
            "count": len(sessions)
        }
    
    except Exception as e:
        return {
            "error": str(e)
        }
# ============================================================


# Original endpoint (keep for backward compatibility)
@app.get("/api/search")
def api_search(keyword: str):
    """
    Original search endpoint - direct keyword search.
    """
    try:
        urls = search_commonhealth(keyword)
        results = []

        for item in urls:
            url = item.get("url")
            article_data = extract_commonhealth_article(url)
            results.append(article_data)

        return {"articles": results}

    except Exception as e:
        return {"error": str(e)}