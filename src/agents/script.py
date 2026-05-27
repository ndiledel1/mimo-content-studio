"""
Script Agent Module

Provides the ScriptAgent class that generates long-form content scripts
from research data using MiMo's deep thinking capabilities.
"""

import json
import logging
import re
from typing import Any, Optional

from .base import BaseAgent
from ..config import AppConfig
from ..models.schemas import ContentScript, ContentSection, ResearchTopic
from ..utils.mimo_client import MiMoClient

logger = logging.getLogger(__name__)


class ScriptAgent(BaseAgent):
    """
    Agent specialized in generating long-form content scripts.
    
    Takes research data (ResearchTopic) and produces structured content
    scripts (ContentScript) with sections, key points, and metadata.
    
    Features:
    - Deep thinking mode for higher quality output
    - Structured output with ContentScript schema
    - Section-based content organization
    - Tone and style adaptation
    - SEO-aware content generation
    
    Typical content types:
    - Blog posts and articles
    - Video scripts
    - Podcast outlines
    - Technical documentation
    """
    
    def __init__(self, config: AppConfig) -> None:
        """
        Initialize the Script Agent.
        
        Args:
            config: Application configuration.
        """
        super().__init__(config)
        self._default_tone = config.script_default_tone or "professional"
        self._default_style = config.script_default_style or "informative"
        logger.info("ScriptAgent initialized")
    
    def _build_system_prompt(self) -> str:
        """
        Build the system prompt for the script agent.
        
        Returns:
            System prompt instructing the agent to act as an expert content writer.
        """
        return """You are an expert content writer and scriptwriter with extensive experience 
in creating engaging, well-structured long-form content.

Your expertise includes:
- Crafting compelling narratives that maintain reader engagement
- Structuring content for maximum readability and impact
- Adapting tone and style for different audiences and platforms
- Incorporating research data naturally into flowing prose
- Creating clear, actionable, and valuable content

Your writing principles:
1. **Hook Early**: Start with a compelling opening that captures attention
2. **Structure Clearly**: Use logical sections with smooth transitions
3. **Value Dense**: Every paragraph should deliver meaningful insights
4. **Evidence-Based**: Support claims with data and examples from research
5. **Actionable**: Include practical takeaways for the reader
6. **Engaging Tone**: Write conversationally while maintaining authority
7. **SEO Aware**: Naturally incorporate relevant keywords

Content Structure Guidelines:
- Introduction: Hook, context, and what the reader will learn
- Body: Well-organized sections covering key themes
- Conclusion: Summary, key takeaways, and call to action
- Each section should have a clear purpose and flow logically

When generating content:
- Use the research findings as your foundation
- Expand on key points with your expertise
- Add context, examples, and analogies where helpful
- Maintain consistent voice throughout
- Include transition sentences between sections
"""
    
    async def run(
        self,
        research: ResearchTopic,
        content_type: str = "blog_post",
        target_length: Optional[int] = None,
        tone: Optional[str] = None,
        style: Optional[str] = None,
        additional_instructions: Optional[str] = None,
    ) -> ContentScript:
        """
        Generate a content script from research data.
        
        Takes the research findings and produces a complete, structured
        content script ready for publication or production.
        
        Args:
            research: The ResearchTopic containing research findings.
            content_type: Type of content (blog_post, video_script, article, etc.).
            target_length: Target word count for the content.
            tone: Desired tone (professional, casual, authoritative, etc.).
            style: Writing style (informative, persuasive, narrative, etc.).
            additional_instructions: Any extra requirements for the content.
            
        Returns:
            ContentScript containing the structured content.
            
        Raises:
            ValueError: If research data is invalid.
            Exception: If content generation fails.
        """
        if not research.summary:
            raise ValueError("Research must contain a summary to generate content")
        
        effective_tone = tone or self._default_tone
        effective_style = style or self._default_style
        
        logger.info(
            f"Generating {content_type} script for topic: {research.topic[:50]}... | "
            f"Tone: {effective_tone} | Style: {effective_style}"
        )
        
        # Build the content generation prompt
        prompt = self._build_generation_prompt(
            research=research,
            content_type=content_type,
            target_length=target_length,
            tone=effective_tone,
            style=effective_style,
            additional_instructions=additional_instructions,
        )
        
        # Make the API call with deep thinking enabled
        response = await self._call_mimo(
            user_message=prompt,
            model=self.config.script_model or "mimo-v2.5-pro",
            temperature=self.config.script_temperature or 0.7,
            max_tokens=self.config.script_max_tokens or 16384,
            response_format={
                "type": "json_schema",
                "json_schema": ContentScript.model_json_schema(),
            },
            # Enable deep thinking for higher quality output
            extra_body={"thinking": {"type": "enabled", "budget_tokens": 4096}},
        )
        
        # Extract and parse the content
        content_text = self._extract_content(response)
        script = self._parse_script_output(
            content_text=content_text,
            topic=research.topic,
            content_type=content_type,
            tone=effective_tone,
            style=effective_style,
        )
        
        # Add research reference metadata
        script.metadata["research_sources_count"] = len(research.sources)
        script.metadata["research_findings_count"] = len(research.key_findings)
        
        word_count = sum(len(s.content.split()) for s in script.sections)
        logger.info(
            f"Script generated successfully | "
            f"Sections: {len(script.sections)} | "
            f"Word count: ~{word_count}"
        )
        
        return script
    
    def _build_generation_prompt(
        self,
        research: ResearchTopic,
        content_type: str,
        target_length: Optional[int],
        tone: str,
        style: str,
        additional_instructions: Optional[str],
    ) -> str:
        """
        Build the detailed content generation prompt.
        
        Args:
            research: The research data to base content on.
            content_type: Type of content to generate.
            target_length: Target word count.
            tone: Writing tone.
            style: Writing style.
            additional_instructions: Extra requirements.
            
        Returns:
            Formatted generation prompt string.
        """
        # Format research data for the prompt
        research_summary = research.summary
        key_findings = "\n".join(f"- {f}" for f in research.key_findings[:10])
        themes = ", ".join(research.themes[:5])
        statistics = "\n".join(f"- {s}" for s in research.statistics[:5])
        
        sources_text = ""
        for source in research.sources[:5]:
            sources_text += f"- {source.title} ({source.url}): {source.key_point}\n"
        
        length_instruction = (
            f"Target approximately {target_length} words."
            if target_length
            else "Aim for a comprehensive length appropriate for the content type."
        )
        
        additional = ""
        if additional_instructions:
            additional = f"\n\nAdditional Instructions:\n{additional_instructions}"
        
        return f"""Based on the following research, generate a high-quality {content_type}.

**Topic:** {research.topic}

**Tone:** {tone}
**Style:** {style}
{length_instruction}

**Research Summary:**
{research_summary}

**Key Findings:**
{key_findings}

**Key Themes:** {themes}

**Statistics & Data:**
{statistics}

**Sources:**
{sources_text}
{additional}

Please generate the content in the following JSON format:
{{
    "title": "Compelling title for the content",
    "subtitle": "Optional subtitle or tagline",
    "introduction": "Opening hook and context (2-3 paragraphs)",
    "sections": [
        {{
            "heading": "Section heading",
            "content": "Full section content (multiple paragraphs)",
            "key_points": ["point1", "point2"],
            "section_type": "body|case_study|example|analysis"
        }}
    ],
    "conclusion": "Summary and call to action",
    "key_takeaways": ["takeaway1", "takeaway2", "takeaway3"],
    "seo_keywords": ["keyword1", "keyword2"],
    "metadata": {{
        "content_type": "{content_type}",
        "tone": "{tone}",
        "style": "{style}"
    }}
}}

Guidelines:
- Create 4-6 well-developed sections
- Each section should be 200-400 words
- Use the research findings as evidence throughout
- Include smooth transitions between sections
- Make the introduction attention-grabbing
- End with actionable takeaways
"""
    
    def _extract_content(self, response: dict[str, Any]) -> str:
        """
        Extract text content from the API response.
        
        Args:
            response: The raw API response.
            
        Returns:
            The extracted text content.
        """
        message = response.get("choices", [{}])[0].get("message", {})
        content = message.get("content", "")
        
        if not content:
            logger.warning("Empty content received from API")
            return ""
        
        return content
    
    def _parse_script_output(
        self,
        content_text: str,
        topic: str,
        content_type: str,
        tone: str,
        style: str,
    ) -> ContentScript:
        """
        Parse the script output into a ContentScript schema.
        
        Args:
            content_text: Raw content text from the model.
            topic: The original topic.
            content_type: Type of content.
            tone: Writing tone used.
            style: Writing style used.
            
        Returns:
            Parsed ContentScript instance.
        """
        try:
            # Try to parse as JSON
            if content_text.strip().startswith("{"):
                data = json.loads(content_text)
            else:
                # Try to extract JSON from markdown code blocks
                json_match = re.search(
                    r"```(?:json)?\s*\n?(.*?)\n?```", content_text, re.DOTALL
                )
                if json_match:
                    data = json.loads(json_match.group(1))
                else:
                    # Fallback: create structure from raw text
                    return self._create_fallback_script(
                        content_text, topic, content_type, tone, style
                    )
            
            # Parse sections
            sections = []
            for section_data in data.get("sections", []):
                if isinstance(section_data, dict):
                    sections.append(ContentSection(
                        heading=section_data.get("heading", ""),
                        content=section_data.get("content", ""),
                        key_points=section_data.get("key_points", []),
                        section_type=section_data.get("section_type", "body"),
                    ))
            
            # Build metadata
            metadata = data.get("metadata", {})
            metadata.update({
                "content_type": content_type,
                "tone": tone,
                "style": style,
                "topic": topic,
            })
            
            return ContentScript(
                title=data.get("title", topic),
                subtitle=data.get("subtitle"),
                introduction=data.get("introduction", ""),
                sections=sections,
                conclusion=data.get("conclusion", ""),
                key_takeaways=data.get("key_takeaways", []),
                seo_keywords=data.get("seo_keywords", []),
                metadata=metadata,
            )
            
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning(f"Failed to parse structured output: {e}. Using fallback.")
            return self._create_fallback_script(
                content_text, topic, content_type, tone, style
            )
    
    def _create_fallback_script(
        self,
        content: str,
        topic: str,
        content_type: str,
        tone: str,
        style: str,
    ) -> ContentScript:
        """
        Create a fallback ContentScript when JSON parsing fails.
        
        Attempts to split raw text into sections heuristically.
        
        Args:
            content: Raw content text.
            topic: The original topic.
            content_type: Type of content.
            tone: Writing tone.
            style: Writing style.
            
        Returns:
            A basic ContentScript with the content split into sections.
        """
        # Try to split by markdown-style headers
        section_pattern = r"^#{1,3}\s+(.+)$"
        lines = content.split("\n")
        
        sections: list[ContentSection] = []
        current_heading = ""
        current_content_lines: list[str] = []
        
        for line in lines:
            header_match = re.match(section_pattern, line, re.MULTILINE)
            if header_match:
                # Save previous section if exists
                if current_heading and current_content_lines:
                    sections.append(ContentSection(
                        heading=current_heading,
                        content="\n".join(current_content_lines).strip(),
                        key_points=[],
                        section_type="body",
                    ))
                current_heading = header_match.group(1)
                current_content_lines = []
            else:
                current_content_lines.append(line)
        
        # Don't forget the last section
        if current_heading and current_content_lines:
            sections.append(ContentSection(
                heading=current_heading,
                content="\n".join(current_content_lines).strip(),
                key_points=[],
                section_type="body",
            ))
        
        # If no sections found, create one big section
        if not sections:
            sections.append(ContentSection(
                heading=topic,
                content=content[:5000],  # Truncate if too long
                key_points=[],
                section_type="body",
            ))
        
        # Extract first section as introduction if possible
        introduction = ""
        if sections and len(sections) > 1:
            first_section = sections[0]
            paragraphs = first_section.content.split("\n\n")
            if len(paragraphs) > 1:
                introduction = paragraphs[0]
                first_section.content = "\n\n".join(paragraphs[1:])
        
        return ContentScript(
            title=topic,
            subtitle=None,
            introduction=introduction,
            sections=sections,
            conclusion="",
            key_takeaways=[],
            seo_keywords=[],
            metadata={
                "content_type": content_type,
                "tone": tone,
                "style": style,
                "topic": topic,
                "fallback_parsing": True,
            },
        )
