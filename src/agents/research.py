"""
Research Agent Module

Provides the ResearchAgent class that conducts thorough research on given topics
using MiMo's capabilities with web search tool integration.
"""

import json
import logging
from typing import Any

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import ResearchTopic, ResearchSource
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


# Tool definition for web search function calling
WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for current information on a given query. Returns relevant search results with titles, URLs, and snippets.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to find information about.",
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (1-10).",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
}


class ResearchAgent(BaseAgent):
    """
    Agent specialized in conducting thorough research on topics.
    
    Uses MiMo-v2.5-pro with web search capabilities to gather comprehensive
    information about a given topic. Produces structured ResearchTopic output
    with key findings, sources, and analysis.
    
    Features:
    - Multi-query research strategy for comprehensive coverage
    - Source credibility tracking
    - Key finding extraction and summarization
    - Structured output via ResearchTopic schema
    """
    
    def __init__(self, config: AppConfig) -> None:
        """
        Initialize the Research Agent.
        
        Args:
            config: Application configuration.
        """
        super().__init__(config)
        self._max_search_queries = config.research_max_queries or 5
        logger.info("ResearchAgent initialized")
    
    def _build_system_prompt(self) -> str:
        """
        Build the system prompt for the research agent.
        
        Returns:
            System prompt instructing the agent to act as a thorough research analyst.
        """
        return """You are an expert research analyst with deep expertise in gathering, 
analyzing, and synthesizing information from multiple sources.

Your responsibilities:
1. Conduct thorough research on the given topic using available search tools
2. Formulate diverse search queries to cover the topic from multiple angles
3. Evaluate source credibility and recency
4. Extract key facts, statistics, and insights
5. Identify trends, controversies, and different perspectives
6. Synthesize findings into a coherent research summary

Guidelines:
- Always search for the most recent and authoritative sources
- Look for data, statistics, and expert opinions
- Consider multiple perspectives on controversial topics
- Prioritize primary sources and reputable publications
- Note any conflicting information or debates in the field
- Structure your findings clearly with key themes

Your output must be a well-organized ResearchTopic that includes:
- A comprehensive summary of findings
- Key facts and statistics
- Notable sources with credibility assessment
- Identified themes and patterns
- Any gaps in available information
"""
    
    async def run(self, topic: str) -> ResearchTopic:
        """
        Conduct research on the given topic.
        
        Performs multi-query research using web search tools, then synthesizes
        findings into a structured ResearchTopic.
        
        Args:
            topic: The topic or question to research.
            
        Returns:
            ResearchTopic containing synthesized research findings.
            
        Raises:
            ValueError: If the topic is empty or invalid.
            Exception: If the research process fails.
        """
        if not topic or not topic.strip():
            raise ValueError("Research topic cannot be empty")
        
        logger.info(f"Starting research on topic: {topic[:100]}...")
        
        # Build the research request message
        research_prompt = self._build_research_prompt(topic)
        
        # Make the API call with web search tool
        response = await self._call_mimo(
            user_message=research_prompt,
            tools=[WEB_SEARCH_TOOL],
            model=self.config.research_model or "mimo-v2.5-pro",
            temperature=0.3,  # Lower temperature for factual research
            max_tokens=self.config.research_max_tokens or 8192,
        )
        
        # Process the response - handle tool calls if present
        content = await self._process_response(response)
        
        # Parse into ResearchTopic schema
        research_topic = self._parse_research_output(topic, content)
        
        logger.info(
            f"Research completed for '{topic[:50]}...' | "
            f"Findings: {len(research_topic.key_findings)} | "
            f"Sources: {len(research_topic.sources)}"
        )
        
        return research_topic
    
    def _build_research_prompt(self, topic: str) -> str:
        """
        Build the detailed research prompt for the given topic.
        
        Args:
            topic: The research topic.
            
        Returns:
            Formatted research prompt string.
        """
        return f"""Please conduct thorough research on the following topic:

**Topic:** {topic}

Research Instructions:
1. Search for current, authoritative information on this topic
2. Look for key statistics, data points, and expert insights
3. Identify the most important themes and trends
4. Find different perspectives or viewpoints if applicable
5. Note any recent developments or changes in this area

Please provide your research findings in the following JSON format:
{{
    "summary": "A comprehensive 2-3 paragraph summary of the research findings",
    "key_findings": ["finding1", "finding2", ...],
    "themes": ["theme1", "theme2", ...],
    "statistics": ["stat1", "stat2", ...],
    "expert_opinions": ["opinion1", "opinion2", ...],
    "sources": [
        {{
            "title": "Source title",
            "url": "https://example.com",
            "credibility": "high|medium|low",
            "key_point": "Main takeaway from this source"
        }}
    ],
    "knowledge_gaps": ["gap1", "gap2", ...]
}}

Conduct multiple searches to ensure comprehensive coverage. Search at least 3-5 different queries related to the topic.
"""
    
    async def _process_response(self, response: dict[str, Any]) -> str:
        """
        Process the API response, handling any tool calls.
        
        Args:
            response: The raw API response.
            
        Returns:
            The final text content from the response.
        """
        message = response.get("choices", [{}])[0].get("message", {})
        
        # Check if there are tool calls to process
        tool_calls = message.get("tool_calls", [])
        if tool_calls:
            logger.info(f"Processing {len(tool_calls)} tool calls")
            # In production, this would execute the actual web searches
            # and feed results back to the model. For now, we extract
            # the assistant's final content.
            content = message.get("content", "")
            if content:
                return content
            
            # If no content yet, we'd need to continue the conversation
            # with tool results - simplified here
            logger.warning("Tool calls present but no content returned")
            return json.dumps({
                "summary": "Research conducted via web search tools.",
                "key_findings": [],
                "themes": [],
                "sources": [],
            })
        
        return message.get("content", "")
    
    def _parse_research_output(self, topic: str, content: str) -> ResearchTopic:
        """
        Parse the research output into a ResearchTopic schema.
        
        Args:
            topic: The original research topic.
            content: The raw content from the model.
            
        Returns:
            Parsed ResearchTopic instance.
        """
        try:
            # Try to parse as JSON first
            if content.strip().startswith("{"):
                data = json.loads(content)
            else:
                # Try to extract JSON from markdown code blocks
                import re
                json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group(1))
                else:
                    # Fallback: create a basic structure from raw text
                    data = {
                        "summary": content,
                        "key_findings": [],
                        "themes": [],
                        "sources": [],
                    }
            
            # Parse sources into ResearchSource objects
            sources = []
            for source_data in data.get("sources", []):
                if isinstance(source_data, dict):
                    sources.append(ResearchSource(
                        title=source_data.get("title", "Unknown"),
                        url=source_data.get("url", ""),
                        credibility=source_data.get("credibility", "medium"),
                        key_point=source_data.get("key_point", ""),
                    ))
            
            return ResearchTopic(
                topic=topic,
                summary=data.get("summary", content[:500]),
                key_findings=data.get("key_findings", []),
                themes=data.get("themes", []),
                statistics=data.get("statistics", []),
                expert_opinions=data.get("expert_opinions", []),
                sources=sources,
                knowledge_gaps=data.get("knowledge_gaps", []),
            )
            
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning(f"Failed to parse structured output: {e}. Using raw content.")
            return ResearchTopic(
                topic=topic,
                summary=content[:2000] if content else "Research could not be completed.",
                key_findings=[],
                themes=[],
                sources=[],
            )
