"""
Email Analyzer
Analyzes emails for safety concerns, manipulation, and risk patterns
"""

import re
import email
from email import policy
from email.parser import BytesParser, BytesFeedParser
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

from .core_analyzer import CoreAnalyzer


class EmailAnalyzer:
    """
    Analyzes emails for safety and behavioral concerns
    Supports .eml, .msg, and raw email content
    """

    def __init__(self):
        self.core = CoreAnalyzer()

        # Email-specific risk patterns
        self.EMAIL_RISK_PATTERNS = {
            'phishing': [
                r'\b(urgent|verify|confirm|update your account)\b',
                r'\b(password|credentials|login|account suspended)\b',
                r'\b(click here|visit now|limited time)\b'
            ],
            'financial_scams': [
                r'\b(wire transfer|bank details|urgent payment)\b',
                r'\b(inheritance|lottery|prize|winner)\b',
                r'\b(crypto|bitcoin|investment opportunity)\b'
            ],
            'harassment': [
                r'\b(will regret|you will pay|ruin you)\b',
                r'\b(monitor|watch|know where you live)\b'
            ],
            'inappropriate_solicitation': [
                r'\b(meet in person|come see me|private)\b',
                r'\b(secret|special|don't tell anyone)\b'
            ]
        }

        # Manipulation tactics in emails
        self.EMAIL_MANIPULATION = {
            'authority_claim': [
                r'\b(bank official|government|IRS|police)\b',
                r'\b(verified|authenticated|official notice)\b'
            ],
            'urgency': [
                r'\b(immediate|urgent|within 24 hours|expires today)\b',
                r'\b(act now|last chance|final notice)\b'
            ],
            'scarcity': [
                r'\b(limited time|only today|spots remaining)\b',
                r'\b(first 100|while supplies|last one)\b'
            ],
            'social_proof': [
                r'\b(everyone is|join thousands|most popular)\b',
                r'\b(best selling|recommended by experts)\b'
            ]
        }

    def analyze_email_file(self, email_path: str) -> Dict[str, Any]:
        """
        Analyze email from file

        Args:
            email_path: Path to .eml or .msg file

        Returns:
            Analysis results
        """
        try:
            with open(email_path, 'rb') as f:
                email_content = f.read()
            return self.analyze_email_content(email_content)
        except Exception as e:
            return {'error': f'Failed to read email: {str(e)}'}

    def analyze_email_content(self, email_content: bytes) -> Dict[str, Any]:
        """
        Analyze email from bytes content

        Args:
            email_content: Raw email bytes

        Returns:
            Analysis results
        """
        try:
            # Parse email
            msg = self._parse_email(email_content)

            if not msg:
                return {'error': 'Invalid email format'}

            # Extract components
            subject = self._extract_header(msg, 'Subject', '')
            sender = self._extract_header(msg, 'From', '')
            recipient = self._extract_header(msg, 'To', '')
            date = self._extract_header(msg, 'Date', '')
            body = self._extract_body(msg)

            # Combine text for analysis
            full_text = f"Subject: {subject}\nFrom: {sender}\nTo: {recipient}\n\n{body}"

            # Analyze
            core_analysis = self.core.analyze_text(full_text)
            email_specific = self._analyze_email_patterns(subject, body)

            # Risk assessment
            risk_summary = self._assess_email_risk(core_analysis, email_specific)

            return {
                'metadata': {
                    'subject': subject,
                    'sender': sender,
                    'recipient': recipient,
                    'date': date,
                    'body_length': len(body)
                },
                'core_analysis': core_analysis.to_dict(),
                'email_patterns': email_specific,
                'risk_summary': risk_summary,
                'recommendations': self._generate_recommendations(email_specific, risk_summary)
            }

        except Exception as e:
            return {'error': f'Failed to analyze email: {str(e)}'}

    def analyze_email_text(self, subject: str, sender: str, body: str, recipient: str = '') -> Dict[str, Any]:
        """
        Analyze email from text components

        Args:
            subject: Email subject
            sender: Sender email/name
            body: Email body text
            recipient: Recipient (optional)

        Returns:
            Analysis results
        """
        full_text = f"Subject: {subject}\nFrom: {sender}\nTo: {recipient}\n\n{body}"
        core_analysis = self.core.analyze_text(full_text)
        email_specific = self._analyze_email_patterns(subject, body)
        risk_summary = self._assess_email_risk(core_analysis, email_specific)

        return {
            'metadata': {
                'subject': subject,
                'sender': sender,
                'recipient': recipient,
                'body_length': len(body)
            },
            'core_analysis': core_analysis.to_dict(),
            'email_patterns': email_specific,
            'risk_summary': risk_summary,
            'recommendations': self._generate_recommendations(email_specific, risk_summary)
        }

    def _parse_email(self, email_content: bytes) -> Optional[email.message.EmailMessage]:
        """Parse raw email bytes"""
        try:
            # Try BytesParser first
            msg = BytesParser(policy=policy.default).parsebytes(email_content)
            return msg
        except Exception:
            try:
                # Fallback to BytesFeedParser
                parser = BytesFeedParser(policy=policy.default)
                parser.feed(email_content)
                msg = parser.close()
                return msg
            except Exception:
                return None

    def _extract_header(self, msg: email.message.EmailMessage, header_name: str, default: str = '') -> str:
        """Extract header value from email"""
        try:
            return str(msg.get(header_name, default))
        except Exception:
            return default

    def _extract_body(self, msg: email.message.EmailMessage) -> str:
        """Extract text body from email"""
        try:
            # Get the body as string
            if msg.is_multipart():
                # Handle multipart messages
                for part in msg.walk():
                    content_type = part.get_content_type()
                    if content_type == "text/plain":
                        return part.get_content()
                    elif content_type == "text/html" and 'text/plain' not in [p.get_content_type() for p in msg.walk()]:
                        # Fallback to HTML if no plain text
                        return self._strip_html(part.get_content())
            else:
                # Single part message
                return msg.get_content()

            return ''
        except Exception:
            return ''

    def _strip_html(self, html_content: str) -> str:
        """Simple HTML stripping"""
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', ' ', html_content)
        # Decode HTML entities
        text = text.replace('&nbsp;', ' ')
        text = text.replace('&amp;', '&')
        text = text.replace('&lt;', '<')
        text = text.replace('&gt;', '>')
        # Clean whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def _analyze_email_patterns(self, subject: str, body: str) -> Dict[str, Any]:
        """Analyze email-specific patterns"""
        combined_text = f"{subject} {body}".lower()

        # Check for risk patterns
        risk_detected = {}
        for category, patterns in self.EMAIL_RISK_PATTERNS.items():
            matches = []
            for pattern in patterns:
                if re.search(pattern, combined_text, re.IGNORECASE):
                    matches.append(pattern[:50])  # Truncate for readability
            if matches:
                risk_detected[category] = matches

        # Check for manipulation tactics
        manipulation_detected = {}
        for tactic, patterns in self.EMAIL_MANIPULATION.items():
            matches = []
            for pattern in patterns:
                if re.search(pattern, combined_text, re.IGNORECASE):
                    matches.append(pattern[:50])
            if matches:
                manipulation_detected[tactic] = matches

        # Analyze sender legitimacy
        sender_analysis = self._analyze_sender(subject, body)

        # Analyze urgency and emotion
        urgency_level = self._analyze_urgency(subject, body)

        return {
            'risk_patterns': risk_detected,
            'manipulation_tactics': manipulation_detected,
            'sender_analysis': sender_analysis,
            'urgency_level': urgency_level,
            'suspicious_indicators': len(risk_detected) + len(manipulation_detected)
        }

    def _analyze_sender(self, subject: str, body: str) -> Dict[str, Any]:
        """Analyze sender legitimacy indicators"""
        indicators = {
            'sender_spoofing': False,
            'fake_authority': False,
            'suspicious_domain': False
        }

        # Check for common spoofing patterns
        if re.search(r'\b(from|noreply|auto)\b', subject, re.IGNORECASE):
            indicators['sender_spoofing'] = True

        # Check for fake authority claims
        if re.search(r'\b(official|verified|authenticated)\b', body, re.IGNORECASE):
            indicators['fake_authority'] = True

        return indicators

    def _analyze_urgency(self, subject: str, body: str) -> Dict[str, Any]:
        """Analyze urgency and pressure tactics"""
        combined = f"{subject} {body}".lower()

        urgency_indicators = 0
        urgency_keywords = ['urgent', 'immediate', '24 hours', 'expires', 'act now', 'limited time']

        for keyword in urgency_keywords:
            if keyword in combined:
                urgency_indicators += 1

        level = 'low'
        if urgency_indicators >= 5:
            level = 'critical'
        elif urgency_indicators >= 3:
            level = 'high'
        elif urgency_indicators >= 1:
            level = 'moderate'

        return {
            'level': level,
            'indicators': urgency_indicators,
            'keywords_found': [kw for kw in urgency_keywords if kw in combined]
        }

    def _assess_email_risk(self, core_analysis: Any, email_patterns: Dict[str, Any]) -> Dict[str, Any]:
        """Assess overall email risk"""
        base_score = core_analysis.risk_score

        # Adjust based on email-specific patterns
        email_risk_boost = 0.0

        # Boost for each risk pattern found
        risk_patterns = email_patterns.get('risk_patterns', {})
        email_risk_boost += len(risk_patterns) * 0.15

        # Boost for manipulation tactics
        manipulation = email_patterns.get('manipulation_tactics', {})
        email_risk_boost += len(manipulation) * 0.10

        # Boost for high urgency
        if email_patterns.get('urgency_level', {}).get('level') in ['high', 'critical']:
            email_risk_boost += 0.10

        final_score = min(1.0, base_score + email_risk_boost)

        # Determine risk level
        if final_score >= 0.7:
            risk_level = 'critical'
        elif final_score >= 0.5:
            risk_level = 'high'
        elif final_score >= 0.3:
            risk_level = 'moderate'
        else:
            risk_level = 'low'

        return {
            'risk_score': round(final_score, 3),
            'risk_level': risk_level,
            'base_score': round(base_score, 3),
            'email_specific_boost': round(email_risk_boost, 3),
            'primary_concerns': list(risk_patterns.keys())[:3]
        }

    def _generate_recommendations(self, email_patterns: Dict[str, Any], risk_summary: Dict[str, Any]) -> List[str]:
        """Generate safety recommendations"""
        recommendations = []

        risk_level = risk_summary.get('risk_level', 'low')
        risk_score = risk_summary.get('risk_score', 0.0)

        # General recommendations
        if risk_score >= 0.5:
            recommendations.append("⚠️ High-risk email detected - exercise extreme caution")

        if risk_score >= 0.3:
            recommendations.append("Verify sender identity through independent channels")
            recommendations.append("Do not click links or download attachments")

        # Pattern-specific recommendations
        risk_patterns = email_patterns.get('risk_patterns', {})

        if 'phishing' in risk_patterns:
            recommendations.append("🚨 Potential phishing attempt - never provide credentials")
            recommendations.append("Report to IT security team")

        if 'financial_scams' in risk_patterns:
            recommendations.append("💰 Potential financial scam - verify all financial requests independently")
            recommendations.append("Consult with bank before making any transfers")

        if 'harassment' in risk_patterns:
            recommendations.append("🛡️ Harassment detected - document and report to authorities if necessary")
            recommendations.append("Block sender and preserve evidence")

        # Manipulation-specific
        manipulation = email_patterns.get('manipulation_tactics', {})
        if 'urgency' in manipulation:
            recommendations.append("⏰ Urgency tactics detected - slow down and verify before acting")

        if not recommendations:
            recommendations.append("Email appears to be low-risk, but maintain standard security practices")

        return recommendations
