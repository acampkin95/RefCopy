"""
NLP Output Adapters

This module provides adapter classes to convert existing analyzer outputs
to the unified NLP output format. Each adapter handles the mapping from
a specific analyzer's native output format to UnifiedNLPOutput.

Usage:
    from nlp.schemas.adapters import CognitiveDistortionAdapter

    # After running the detector
    detector = CognitiveDistortionDetector()
    result = detector.detect_distortions(messages)

    # Convert to unified format
    unified = CognitiveDistortionAdapter.to_unified(result)
    json_output = unified.to_json()

Version: 1.0.0
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Any, Optional

from .unified_output import (
    UnifiedNLPOutput,
    DetectedPattern,
    RiskAssessment,
    ProcessingMetadata,
    Findings,
    InputSummary,
    ClinicalIndicators,
    ClinicalScales,
    RelationshipDynamics,
    LinguisticAnalysis,
    Recommendations,
    SpeakerProfile,
    ConversationAnalysis,
    RiskFactor,
    ProtectiveFactor,
    TherapeuticIntervention,
    CrisisResource,
    normalize_risk_level,
    normalize_severity_to_score,
    DEFAULT_CRISIS_RESOURCES
)

logger = logging.getLogger(__name__)


class BaseAdapter:
    """Base class for all adapters with common utilities"""

    @staticmethod
    def extract_context(text: str, position: int, context_length: int = 60) -> str:
        """Extract context around a match position"""
        start = max(0, position - context_length)
        end = min(len(text), position + context_length)
        return text[start:end].strip()

    @staticmethod
    def calculate_overall_risk(
        pattern_count: int,
        max_severity: float,
        avg_confidence: float
    ) -> float:
        """Calculate overall risk score from patterns"""
        if pattern_count == 0:
            return 0.0

        # Weighted combination
        density_factor = min(pattern_count / 10, 1.0) * 0.3
        severity_factor = max_severity * 0.5
        confidence_factor = avg_confidence * 0.2

        return min(density_factor + severity_factor + confidence_factor, 1.0)

    @staticmethod
    def score_to_risk_level(score: float) -> str:
        """Convert numeric score to risk level"""
        if score < 0.05:
            return "no_risk"
        elif score < 0.20:
            return "low"
        elif score < 0.45:
            return "moderate"
        elif score < 0.70:
            return "high"
        elif score < 0.90:
            return "critical"
        else:
            return "imminent"


class CognitiveDistortionAdapter(BaseAdapter):
    """
    Adapter for CognitiveDistortionDetector output.

    Converts DistortionProfile and CognitiveDistortion dataclasses
    to UnifiedNLPOutput format.
    """

    CBT_CODES = {
        'all_or_nothing_thinking': 'CBT-01',
        'overgeneralization': 'CBT-02',
        'mental_filtering': 'CBT-03',
        'catastrophizing': 'CBT-04',
        'personalization': 'CBT-05',
        'should_must_statement': 'CBT-06',
        'emotional_reasoning': 'CBT-07',
        'fortune_telling': 'CBT-08',
        'label_making': 'CBT-09',
        'mind_reading': 'CBT-10',
        'magnification': 'CBT-11',
        'minimization': 'CBT-12',
        'blame_internal': 'CBT-13',
        'blame_external': 'CBT-14',
        'perfectionism': 'CBT-15',
        'guilt': 'CBT-16'
    }

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """
        Convert CognitiveDistortionDetector output to UnifiedNLPOutput.

        Args:
            analysis_result: Output from detect_distortions() method
            messages: Original messages (optional, for input summary)
            processing_time_ms: Time taken for analysis

        Returns:
            UnifiedNLPOutput instance
        """
        distortions_by_speaker = analysis_result.get('distortions_by_speaker', {})
        distortion_profiles = analysis_result.get('distortion_profiles', {})
        summary = analysis_result.get('summary', {})

        # Build detected patterns
        detected_patterns = []
        all_severities = []
        all_confidences = []

        for speaker, distortions in distortions_by_speaker.items():
            for d in distortions:
                severity_score = normalize_severity_to_score(d.severity)
                all_severities.append(severity_score)
                all_confidences.append(d.confidence)

                pattern = DetectedPattern(
                    pattern_id=f"cog_dist_{d.distortion_type}_{d.message_index}",
                    category="cognitive_distortion",
                    subcategory=d.distortion_type,
                    matched_text=" ".join(d.triggering_words) if d.triggering_words else "",
                    context_text=d.text_segment,
                    severity=severity_score,
                    confidence=d.confidence,
                    message_index=d.message_index,
                    speaker=speaker,
                    clinical_framework=f"Burns CBT {cls.CBT_CODES.get(d.distortion_type, 'CBT-XX')}",
                    supporting_evidence=d.supporting_evidence,
                    description=f"{d.distortion_type.replace('_', ' ').title()} detected"
                )
                detected_patterns.append(pattern)

        # Calculate category scores from profiles
        total_distortions = sum(p.total_distortions for p in distortion_profiles.values())
        category_scores = {}
        for profile in distortion_profiles.values():
            for dtype, count in profile.distortion_types.items():
                category_scores[dtype] = category_scores.get(dtype, 0) + count

        # Normalize category scores to 0-1
        if total_distortions > 0:
            category_scores = {
                k: min(v / max(total_distortions, 1), 1.0)
                for k, v in category_scores.items()
            }

        # Build risk assessment
        max_severity = max(all_severities) if all_severities else 0.0
        avg_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0
        overall_score = cls.calculate_overall_risk(
            len(detected_patterns), max_severity, avg_confidence
        )

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score),
            overall_score=overall_score,
            confidence=avg_confidence,
            risk_trajectory="stable"
        )

        # Build clinical indicators
        clinical_indicators = ClinicalIndicators()
        for speaker, profile in distortion_profiles.items():
            if profile.dsm5_severity_staging != "none":
                clinical_indicators.dsm5_criteria[f"cognitive_distortion_{speaker}"] = {
                    "criterion_code": "CBT",
                    "criterion_name": "Cognitive Distortion Pattern",
                    "severity": profile.dsm5_severity_staging,
                    "indicators_present": profile.total_distortions
                }

            if profile.co_morbidity_risk:
                clinical_indicators.icd11_dimensions.update({
                    f"{speaker}_depression_risk": profile.co_morbidity_risk.get('depression', 0),
                    f"{speaker}_anxiety_risk": profile.co_morbidity_risk.get('anxiety', 0)
                })

        # Build linguistic analysis
        distortion_summary = []
        for dtype, count in summary.get('distortion_distribution', {}).items():
            # Determine severity based on count
            if count >= 5:
                sev = "severe"
            elif count >= 3:
                sev = "moderate"
            else:
                sev = "mild"

            distortion_summary.append({
                "type": dtype,
                "count": count,
                "severity": sev
            })

        linguistic_analysis = LinguisticAnalysis(
            cognitive_distortions=distortion_summary,
            coherence_score=sum(
                p.cognitive_flexibility for p in distortion_profiles.values()
            ) / max(len(distortion_profiles), 1)
        )

        # Build recommendations
        recommendations = cls._build_recommendations(distortion_profiles, detected_patterns)

        # Build speaker profiles
        speaker_profiles = {}
        for speaker, profile in distortion_profiles.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                pattern_count=profile.total_distortions,
                risk_level=cls.score_to_risk_level(
                    normalize_severity_to_score(profile.avg_severity)
                ),
                primary_concerns=[profile.distortion_cluster] if profile.distortion_cluster != "none" else [],
                category_scores={
                    k: v / max(profile.total_distortions, 1)
                    for k, v in profile.distortion_types.items()
                },
                profile_specific_data={
                    "cognitive_flexibility": profile.cognitive_flexibility,
                    "rumination_score": profile.rumination_score,
                    "coping_skill_level": profile.coping_skill_level,
                    "core_belief_schema": profile.core_belief_schema,
                    "defense_mechanism": profile.defense_mechanism
                }
            )

        # Build findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=category_scores,
            primary_findings=[
                f"Most common distortion: {summary.get('most_common_distortion', 'None')}",
                f"Total distortions detected: {summary.get('total_distortions', 0)}",
                f"Speakers with distortions: {summary.get('speakers_with_distortions', 0)}"
            ],
            unique_pattern_count=len(summary.get('distortion_distribution', {})),
            total_pattern_count=summary.get('total_distortions', 0)
        )

        # Build processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        # Build input summary
        input_summary = None
        if messages:
            speakers = list(set(m.get('sender', 'Unknown') for m in messages))
            input_summary = InputSummary(
                total_messages=len(messages),
                total_speakers=len(speakers),
                speaker_names=speakers
            )

        return UnifiedNLPOutput(
            analyzer_type="cognitive_distortion_detector",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            input_summary=input_summary,
            clinical_indicators=clinical_indicators,
            linguistic_analysis=linguistic_analysis,
            recommendations=recommendations,
            speaker_profiles=speaker_profiles,
            extensions={
                "summary": summary,
                "distortion_profiles_raw": {
                    k: {
                        "total_distortions": v.total_distortions,
                        "avg_severity": v.avg_severity,
                        "distortion_cluster": v.distortion_cluster,
                        "cognitive_flexibility": v.cognitive_flexibility
                    }
                    for k, v in distortion_profiles.items()
                }
            }
        )

    @classmethod
    def _build_recommendations(
        cls,
        profiles: Dict[str, Any],
        patterns: List[DetectedPattern]
    ) -> Recommendations:
        """Build recommendations based on distortion patterns"""
        interventions = []
        safety_planning = []

        # Common interventions by distortion type
        for pattern in patterns:
            if pattern.subcategory == "catastrophizing":
                interventions.append(TherapeuticIntervention(
                    intervention="Probability Analysis",
                    modality="CBT",
                    target="Catastrophizing"
                ))
            elif pattern.subcategory == "all_or_nothing_thinking":
                interventions.append(TherapeuticIntervention(
                    intervention="Continuum Technique",
                    modality="CBT",
                    target="Black-and-white thinking"
                ))
            elif pattern.subcategory == "personalization":
                interventions.append(TherapeuticIntervention(
                    intervention="Responsibility Pie Chart",
                    modality="CBT",
                    target="Self-blame patterns"
                ))

        # Deduplicate interventions
        seen = set()
        unique_interventions = []
        for i in interventions:
            key = (i.intervention, i.target)
            if key not in seen:
                seen.add(key)
                unique_interventions.append(i)

        return Recommendations(
            therapeutic_interventions=unique_interventions[:5],  # Top 5
            safety_planning=safety_planning,
            monitoring_frequency="weekly",
            protective_factors_to_strengthen=[
                "Cognitive flexibility",
                "Reality testing",
                "Evidence-based thinking"
            ]
        )


class TraumaLanguageAdapter(BaseAdapter):
    """
    Adapter for TraumaLanguageDetector output.

    Converts TraumaProfile and TraumaIndicator dataclasses
    to UnifiedNLPOutput format with DSM-5 PTSD criteria alignment.
    """

    DSM5_CRITERION_MAP = {
        'dissociation': 'DSM-5 PTSD Criterion B (Re-experiencing)',
        're_experiencing': 'DSM-5 PTSD Criterion B (Re-experiencing)',
        'avoidance': 'DSM-5 PTSD Criterion C (Avoidance)',
        'self_blame': 'DSM-5 PTSD Criterion D (Negative alterations)',
        'shame': 'DSM-5 PTSD Criterion D (Negative alterations)',
        'hypervigilance': 'DSM-5 PTSD Criterion E (Arousal)',
        'safety_concern': 'DSM-5 PTSD Criterion E (Arousal)',
        'trust_issue': 'ICD-11 C-PTSD Disturbance in Relationships'
    }

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """
        Convert TraumaLanguageDetector output to UnifiedNLPOutput.
        """
        indicators_by_speaker = analysis_result.get('trauma_indicators_by_speaker', {})
        trauma_profiles = analysis_result.get('trauma_profiles', {})

        # Build detected patterns
        detected_patterns = []
        all_severities = []
        all_confidences = []

        for speaker, indicators in indicators_by_speaker.items():
            for ind in indicators:
                severity_score = normalize_severity_to_score(ind.clinical_significance)
                all_severities.append(severity_score)
                all_confidences.append(ind.confidence)

                pattern = DetectedPattern(
                    pattern_id=f"trauma_{ind.indicator_type}_{ind.message_index}",
                    category="trauma_language",
                    subcategory=ind.indicator_type,
                    matched_text=ind.text_segment[:100] if ind.text_segment else "",
                    context_text=ind.text_segment,
                    severity=severity_score,
                    confidence=ind.confidence,
                    message_index=ind.message_index,
                    speaker=speaker,
                    clinical_framework=cls.DSM5_CRITERION_MAP.get(
                        ind.indicator_type,
                        ind.dsm5_criterion or "Trauma Response"
                    ),
                    supporting_evidence=ind.supporting_evidence,
                    requires_immediate_action=ind.clinical_significance in ("severe", "critical"),
                    description=f"Trauma indicator: {ind.indicator_type.replace('_', ' ').title()}"
                )
                detected_patterns.append(pattern)

        # Build risk assessment
        max_severity = max(all_severities) if all_severities else 0.0
        avg_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0

        # Check for critical indicators
        requires_immediate = any(
            p.requires_immediate_action for p in detected_patterns
        )

        overall_score = cls.calculate_overall_risk(
            len(detected_patterns), max_severity, avg_confidence
        )

        if requires_immediate:
            overall_score = max(overall_score, 0.75)

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score),
            overall_score=overall_score,
            confidence=avg_confidence,
            requires_immediate_action=requires_immediate,
            estimated_urgency="days" if overall_score > 0.45 else "weeks",
            risk_trajectory="stable"
        )

        # Build clinical indicators with DSM-5 PTSD criteria
        clinical_indicators = ClinicalIndicators()
        for speaker, profile in trauma_profiles.items():
            clinical_indicators.dsm5_criteria[f"ptsd_{speaker}"] = {
                "criterion_code": "PTSD",
                "criterion_name": "Post-Traumatic Stress Disorder",
                "severity": profile.ptsd_symptom_severity,
                "indicators_present": profile.dsm5_symptom_count,
                "indicators_required": 6,
                "criterion_met": profile.dsm5_criterion_met,
                "criteria_detail": {
                    "B_re_experiencing": profile.criterion_b_re_experiencing,
                    "C_avoidance": profile.criterion_c_avoidance,
                    "D_cognitive_mood": profile.criterion_d_cognitive_mood,
                    "E_arousal": profile.criterion_e_arousal
                }
            }

            # ICD-11 C-PTSD dimensions
            clinical_indicators.icd11_dimensions[f"{speaker}_core_symptoms"] = (
                profile.core_symptoms_present / 3  # Normalize
            )
            clinical_indicators.icd11_dimensions[f"{speaker}_self_regulation"] = (
                profile.disturbance_self_regulation / 2
            )
            clinical_indicators.icd11_dimensions[f"{speaker}_relationships"] = (
                profile.disturbance_relationships / 2
            )

        # Build recommendations
        recommendations = cls._build_trauma_recommendations(trauma_profiles, requires_immediate)

        # Build speaker profiles
        speaker_profiles = {}
        for speaker, profile in trauma_profiles.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                pattern_count=(
                    profile.dissociation_markers +
                    profile.hypervigilance_markers +
                    profile.avoidance_markers +
                    profile.re_experiencing_markers
                ),
                risk_level=normalize_risk_level(profile.ptsd_symptom_severity),
                primary_concerns=[
                    f"PTSD severity: {profile.ptsd_symptom_severity}",
                    f"Trauma type: {profile.trauma_type_classification}",
                    f"Processing stage: {profile.trauma_processing_stage}"
                ],
                profile_specific_data={
                    "trauma_exposure_likelihood": profile.trauma_exposure_likelihood,
                    "dissociative_tendency": profile.dissociative_tendency,
                    "hypervigilance_level": profile.hypervigilance_level,
                    "safety_perception": profile.safety_perception,
                    "interpersonal_trust_level": profile.interpersonal_trust_level,
                    "resilience_score": profile.resilience_score,
                    "post_traumatic_growth_markers": profile.post_traumatic_growth_markers,
                    "icd11_c_ptsd_severity": profile.icd11_c_ptsd_severity
                }
            )

        # Build findings
        category_scores = {}
        for profile in trauma_profiles.values():
            category_scores["dissociation"] = max(
                category_scores.get("dissociation", 0),
                profile.dissociative_tendency
            )
            category_scores["hypervigilance"] = max(
                category_scores.get("hypervigilance", 0),
                profile.hypervigilance_level
            )
            category_scores["avoidance"] = max(
                category_scores.get("avoidance", 0),
                profile.avoidance_behavior_strength
            )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=category_scores,
            primary_findings=[
                f"Trauma indicators detected across {len(trauma_profiles)} speaker(s)",
                f"Most severe PTSD staging: {max((p.ptsd_symptom_severity for p in trauma_profiles.values()), default='none')}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Build processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="trauma_language_detector",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            clinical_indicators=clinical_indicators,
            recommendations=recommendations,
            speaker_profiles=speaker_profiles
        )

    @classmethod
    def _build_trauma_recommendations(
        cls,
        profiles: Dict[str, Any],
        requires_immediate: bool
    ) -> Recommendations:
        """Build trauma-informed recommendations"""
        immediate_actions = []
        if requires_immediate:
            immediate_actions = [
                "Conduct comprehensive trauma assessment",
                "Evaluate safety and stabilization needs",
                "Consider trauma-informed crisis intervention"
            ]

        interventions = [
            TherapeuticIntervention(
                intervention="Trauma-Focused CBT (TF-CBT)",
                modality="CBT",
                target="Trauma processing"
            ),
            TherapeuticIntervention(
                intervention="EMDR (Eye Movement Desensitization and Reprocessing)",
                modality="EMDR",
                target="Trauma memory processing"
            ),
            TherapeuticIntervention(
                intervention="Grounding techniques",
                modality="Skills Training",
                target="Dissociation management"
            )
        ]

        return Recommendations(
            immediate_actions=immediate_actions,
            therapeutic_interventions=interventions,
            safety_planning=[
                "Identify trauma triggers",
                "Develop grounding techniques toolkit",
                "Create safety signal with support person"
            ],
            monitoring_frequency="weekly" if requires_immediate else "as_needed",
            crisis_resources=DEFAULT_CRISIS_RESOURCES,
            protective_factors_to_strengthen=[
                "Social support network",
                "Coping skills",
                "Resilience factors"
            ]
        )


class SelfHarmIndicatorAdapter(BaseAdapter):
    """
    Adapter for SelfHarmIndicatorDetector output.

    Handles C-SSRS level mapping and crisis escalation.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """
        Convert SelfHarmIndicatorDetector output to UnifiedNLPOutput.

        CRITICAL: This adapter handles high-risk content and ensures
        appropriate crisis resources are always included.
        """
        patterns = analysis_result.get('patterns', [])
        risk_level = analysis_result.get('risk_level', 'low')
        c_ssrs_score = analysis_result.get('c_ssrs_score', 0)
        c_ssrs_level = analysis_result.get('c_ssrs_level', 0)
        protective_factors = analysis_result.get('protective_factors', [])
        immediate_danger = analysis_result.get('immediate_danger', False)

        # Build detected patterns
        detected_patterns = []
        for p in patterns:
            severity = normalize_severity_to_score(p.get('severity', 'moderate'))
            pattern = DetectedPattern(
                pattern_id=f"self_harm_{p.get('category', 'unknown')}_{p.get('message_index', 0)}",
                category="self_harm",
                subcategory=p.get('subcategory', ''),
                matched_text=p.get('matched_text', ''),
                context_text=p.get('context', ''),
                severity=severity,
                confidence=p.get('confidence', 0.7),
                message_index=p.get('message_index', 0),
                clinical_framework=p.get('clinical_framework', f"C-SSRS Level {c_ssrs_level}"),
                requires_immediate_action=p.get('requires_immediate_action', False)
            )
            detected_patterns.append(pattern)

        # Build risk assessment - CRITICAL HANDLING
        overall_score = max(c_ssrs_score / 25, 0.0)  # C-SSRS max is 25
        if immediate_danger:
            overall_score = max(overall_score, 0.90)

        # Map C-SSRS to risk level
        if c_ssrs_level >= 4:
            risk_level = "critical" if not immediate_danger else "imminent"
        elif c_ssrs_level >= 3:
            risk_level = "high"
        elif c_ssrs_level >= 2:
            risk_level = "moderate"
        else:
            risk_level = normalize_risk_level(risk_level)

        risk_assessment = RiskAssessment(
            risk_level=risk_level,
            overall_score=overall_score,
            confidence=0.85,  # High confidence for safety-critical
            requires_immediate_action=immediate_danger or c_ssrs_level >= 4,
            estimated_urgency="immediate" if immediate_danger else (
                "hours" if c_ssrs_level >= 4 else "days"
            ),
            risk_factors=[
                RiskFactor(factor="Active suicidal ideation", severity=c_ssrs_level / 5, evidence=f"C-SSRS Level {c_ssrs_level}")
            ] if c_ssrs_level > 0 else [],
            protective_factors=[
                ProtectiveFactor(factor=pf, strength=0.5, evidence="Self-reported")
                for pf in protective_factors
            ],
            risk_trajectory="escalating" if c_ssrs_level >= 3 else "stable"
        )

        # Clinical scales
        clinical_indicators = ClinicalIndicators(
            clinical_scales=ClinicalScales(
                c_ssrs_level=c_ssrs_level,
                c_ssrs_score=c_ssrs_score
            )
        )

        # ALWAYS include crisis resources for self-harm content
        recommendations = Recommendations(
            immediate_actions=[
                "Ensure immediate safety",
                "Remove access to means",
                "Do not leave person alone"
            ] if immediate_danger else [],
            safety_planning=[
                "Identify warning signs",
                "Create list of coping strategies",
                "Identify support contacts",
                "Make environment safe"
            ],
            monitoring_frequency="continuous" if immediate_danger else "hourly",
            crisis_resources=DEFAULT_CRISIS_RESOURCES
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={"self_harm": overall_score},
            primary_findings=[
                f"C-SSRS Level: {c_ssrs_level}",
                f"Immediate danger: {'Yes' if immediate_danger else 'No'}",
                f"Protective factors identified: {len(protective_factors)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            confidence_calibration="calibrated"  # Safety-critical
        )

        return UnifiedNLPOutput(
            analyzer_type="self_harm_indicator_detector",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            clinical_indicators=clinical_indicators,
            recommendations=recommendations
        )


class SentimentAnalyzerAdapter(BaseAdapter):
    """Adapter for SentimentAnalyzer output"""

    SENTIMENT_MAP = {
        "very negative": "very_negative",
        "negative": "negative",
        "neutral": "neutral",
        "positive": "positive",
        "very positive": "very_positive"
    }

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert SentimentAnalyzer output to UnifiedNLPOutput"""

        speaker_sentiments = analysis_result.get('speaker_sentiments', {})
        conversation_sentiment = analysis_result.get('conversation_sentiment', {})
        trajectory = analysis_result.get('sentiment_trajectory', 'stable')

        # Build linguistic analysis
        avg_valence = conversation_sentiment.get('average_sentiment', 0)
        sentiment_label = conversation_sentiment.get('overall_label', 'neutral')

        linguistic_analysis = LinguisticAnalysis(
            emotional_valence=avg_valence,
            emotional_intensity=abs(avg_valence),
            sentiment_label=cls.SENTIMENT_MAP.get(sentiment_label.lower(), "neutral"),
            subjectivity=conversation_sentiment.get('subjectivity', 0.5),
            dominant_emotions=conversation_sentiment.get('dominant_emotions', [])[:5]
        )

        # Build speaker profiles
        speaker_profiles = {}
        for speaker, sentiment_data in speaker_sentiments.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                profile_specific_data={
                    "average_sentiment": sentiment_data.get('average', 0),
                    "sentiment_variance": sentiment_data.get('variance', 0),
                    "emotional_range": sentiment_data.get('range', 0)
                }
            )

        # Build conversation analysis
        conversation_analysis = ConversationAnalysis(
            risk_trajectory=(
                "escalating" if trajectory == "declining" else
                "de-escalating" if trajectory == "improving" else
                "stable"
            )
        )

        # Risk assessment based on sentiment
        risk_score = max(0, -avg_valence) * 0.5  # Negative sentiment increases risk
        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=risk_score,
            confidence=0.6,
            risk_trajectory=conversation_analysis.risk_trajectory
        )

        findings = Findings(
            detected_patterns=[],
            category_scores={"negative_sentiment": max(0, -avg_valence)},
            primary_findings=[
                f"Overall sentiment: {sentiment_label}",
                f"Sentiment trajectory: {trajectory}"
            ]
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="sentiment_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            linguistic_analysis=linguistic_analysis,
            speaker_profiles=speaker_profiles,
            conversation_analysis=conversation_analysis
        )


class LinguisticComplexityAdapter(BaseAdapter):
    """
    Adapter for LinguisticComplexityAnalyzer output.

    Maps linguistic complexity metrics to the linguistic_analysis section
    of the unified output schema.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert LinguisticComplexityAnalyzer output to UnifiedNLPOutput"""

        # Handle both single result and conversation analysis
        if 'speaker_complexity' in analysis_result:
            # Conversation analysis result
            speaker_complexity = analysis_result.get('speaker_complexity', {})
            avg_complexity = analysis_result.get('conversation_avg_complexity_score', 0.0)
            avg_flesch = analysis_result.get('conversation_avg_flesch_reading_ease', 0.0)
        else:
            # Single text analysis (LinguisticComplexityResult dataclass)
            speaker_complexity = {}
            avg_complexity = getattr(analysis_result, 'overall_complexity_score', 0.0)
            avg_flesch = getattr(analysis_result, 'flesch_reading_ease', 0.0)

        # Build linguistic analysis section
        linguistic_analysis = LinguisticAnalysis(
            linguistic_complexity={
                'flesch_kincaid_grade': getattr(analysis_result, 'flesch_kincaid_grade', 0.0),
                'flesch_reading_ease': avg_flesch,
                'gunning_fog_index': getattr(analysis_result, 'gunning_fog_index', 0.0),
                'smog_grade': getattr(analysis_result, 'smog_grade', 0.0),
                'type_token_ratio': getattr(analysis_result, 'type_token_ratio', 0.0),
                'yules_k_score': getattr(analysis_result, 'yules_k_score', 0.0),
                'avg_sentence_length': getattr(analysis_result, 'avg_sentence_length', 0.0),
                'avg_word_length': getattr(analysis_result, 'avg_word_length', 0.0),
                'formality_score': getattr(analysis_result, 'formality_score', 0.5),
                'overall_complexity_score': avg_complexity,
            },
            coherence_score=1.0 - getattr(analysis_result, 'complexity_shift_magnitude', 0.0),
            subjectivity=getattr(analysis_result, 'entropy_score', 0.5),
        )

        # Build detected patterns for complexity shifts
        detected_patterns = []
        if getattr(analysis_result, 'sudden_shift_detected', False):
            pattern = DetectedPattern(
                pattern_id="complexity_shift_detected",
                category="linguistic_complexity",
                subcategory="complexity_shift",
                matched_text="",
                severity=getattr(analysis_result, 'complexity_shift_magnitude', 0.0),
                confidence=getattr(analysis_result, 'confidence', 0.7),
                description="Sudden complexity shift detected - potential impersonation indicator"
            )
            detected_patterns.append(pattern)

        # Add domain vocabulary patterns
        domain_vocab = getattr(analysis_result, 'domain_vocabulary_detected', [])
        domain_type = getattr(analysis_result, 'domain_type', 'general')
        if domain_type != 'general' and domain_vocab:
            pattern = DetectedPattern(
                pattern_id=f"domain_{domain_type}",
                category="linguistic_complexity",
                subcategory="domain_vocabulary",
                matched_text=", ".join(domain_vocab[:5]),
                severity=0.3,
                confidence=0.8,
                description=f"Domain-specific vocabulary detected: {domain_type}"
            )
            detected_patterns.append(pattern)

        # Build speaker profiles from conversation analysis
        speaker_profiles = {}
        for speaker, data in speaker_complexity.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                message_count=data.get('message_count', 0),
                profile_specific_data={
                    'avg_flesch_kincaid': data.get('avg_flesch_kincaid', 0.0),
                    'avg_complexity_score': data.get('avg_complexity_score', 0.0),
                    'dominant_register': data.get('dominant_register', 'neutral')
                }
            )

        # Risk assessment (low risk for complexity analysis)
        complexity_level = getattr(analysis_result, 'complexity_level', 'moderate')
        risk_score = 0.1 if complexity_level in ('simple', 'moderate') else 0.2
        if getattr(analysis_result, 'sudden_shift_detected', False):
            risk_score = max(risk_score, 0.4)  # Elevated for impersonation risk

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=risk_score,
            confidence=getattr(analysis_result, 'confidence', 0.7)
        )

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'complexity': avg_complexity,
                'readability': avg_flesch / 100 if avg_flesch else 0.0,
            },
            primary_findings=[
                f"Complexity level: {complexity_level}",
                f"Register type: {getattr(analysis_result, 'register_type', 'neutral')}",
                f"Domain type: {domain_type}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 1
        )

        return UnifiedNLPOutput(
            analyzer_type="linguistic_complexity_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            linguistic_analysis=linguistic_analysis,
            speaker_profiles=speaker_profiles,
            extensions={
                'complexity_level': complexity_level,
                'register_type': getattr(analysis_result, 'register_type', 'neutral'),
                'domain_type': domain_type,
                'difficult_words': getattr(analysis_result, 'difficult_words', [])[:10]
            }
        )


class LinguisticMirroringAdapter(BaseAdapter):
    """
    Adapter for LinguisticMirroringDetector output.

    Maps mirroring patterns to relationship_dynamics and linguistic_analysis sections.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert LinguisticMirroringDetector output to UnifiedNLPOutput"""

        # Extract from result (either dict or dataclass)
        mirroring_score = getattr(analysis_result, 'mirroring_score', 0.0)
        mirroring_level = getattr(analysis_result, 'mirroring_level', 'none')

        # Handle vocabulary_convergence which may be nested
        vocab_convergence = getattr(analysis_result, 'vocabulary_convergence', 0.0)
        if hasattr(vocab_convergence, 'convergence_score'):
            vocab_convergence = vocab_convergence.convergence_score

        syntax_mimicry = getattr(analysis_result, 'syntax_mimicry_score', 0.0)
        style_adaptation = getattr(analysis_result, 'style_adaptation_score', 0.0)
        formality_convergence = getattr(analysis_result, 'formality_convergence', 0.0)

        # Build relationship dynamics
        communication_patterns = []
        if mirroring_level in ('moderate', 'strong'):
            communication_patterns.append('linguistic_mirroring')
        if formality_convergence > 0.6:
            communication_patterns.append('formality_matching')
        if getattr(analysis_result, 'emoji_mimicry', 0.0) > 0.3:
            communication_patterns.append('emoji_mimicry')
        if getattr(analysis_result, 'slang_adoption_score', 0.0) > 0.3:
            communication_patterns.append('slang_adoption')

        relationship_dynamics = RelationshipDynamics(
            communication_patterns=communication_patterns,
            reciprocity_score=mirroring_score
        )

        # Build linguistic analysis
        linguistic_analysis = LinguisticAnalysis(
            coherence_score=mirroring_score,  # High mirroring = coherent communication
            linguistic_complexity={
                'vocabulary_convergence': vocab_convergence if isinstance(vocab_convergence, float) else 0.0,
                'syntax_mimicry': syntax_mimicry,
                'style_adaptation': style_adaptation,
                'formality_convergence': formality_convergence,
                'phrase_echo_ratio': getattr(analysis_result, 'phrase_echo_ratio', 0.0),
                'tone_similarity': getattr(analysis_result, 'tone_similarity', 0.0)
            }
        )

        # Build detected patterns
        detected_patterns = []
        mirroring_evidence = getattr(analysis_result, 'mirroring_evidence', [])
        for i, evidence in enumerate(mirroring_evidence[:10]):
            pattern = DetectedPattern(
                pattern_id=f"mirroring_{evidence.get('type', 'unknown')}_{i}",
                category="linguistic_mirroring",
                subcategory=evidence.get('type', 'unknown'),
                matched_text=str(evidence.get('examples', [])[:3]),
                severity=mirroring_score,
                confidence=getattr(analysis_result, 'confidence', 0.5),
                description=f"Mirroring evidence: {evidence.get('type', 'unknown')}"
            )
            detected_patterns.append(pattern)

        # Build speaker profiles
        speaker_mirroring = getattr(analysis_result, 'speaker_mirroring_index', {})
        speaker_profiles = {}
        for speaker, index in speaker_mirroring.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                profile_specific_data={
                    'mirroring_index': index,
                    'mirroring_tendency': 'high' if index > 0.6 else ('moderate' if index > 0.3 else 'low')
                }
            )

        # Risk assessment (mirroring is generally neutral/positive)
        risk_score = 0.05  # Base low risk
        if mirroring_level == 'strong':
            risk_score = 0.15  # Slight elevation for potential manipulation through rapport

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=risk_score,
            confidence=getattr(analysis_result, 'confidence', 0.5)
        )

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'vocabulary_convergence': vocab_convergence if isinstance(vocab_convergence, float) else 0.0,
                'syntax_mimicry': syntax_mimicry,
                'style_adaptation': style_adaptation
            },
            primary_findings=[
                f"Mirroring level: {mirroring_level}",
                f"Mirroring score: {mirroring_score:.2f}",
                f"Shared vocabulary: {len(getattr(analysis_result, 'shared_vocabulary', []))} words"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="linguistic_mirroring_detector",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            relationship_dynamics=relationship_dynamics,
            linguistic_analysis=linguistic_analysis,
            speaker_profiles=speaker_profiles,
            extensions={
                'shared_vocabulary': getattr(analysis_result, 'shared_vocabulary', [])[:20],
                'shared_phrases': getattr(analysis_result, 'shared_phrases', [])[:10],
                'shared_emoticons': getattr(analysis_result, 'shared_emoticons', []),
                'adaptation_timeline': getattr(analysis_result, 'adaptation_timeline', [])[:10]
            }
        )


class PolitenessAdapter(BaseAdapter):
    """
    Adapter for PolitenessAnalyzer output.

    Maps politeness metrics to linguistic_analysis and relationship_dynamics.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert PolitenessAnalyzer output to UnifiedNLPOutput"""

        politeness_score = getattr(analysis_result, 'politeness_score', 0.5)
        politeness_level = getattr(analysis_result, 'politeness_level', 'neutral')
        formality_level = getattr(analysis_result, 'formality_level', 0.5)
        formality_class = getattr(analysis_result, 'formality_classification', 'neutral')

        # Build linguistic analysis
        linguistic_analysis = LinguisticAnalysis(
            emotional_valence=politeness_score - 0.5,  # Map to -0.5 to 0.5
            emotional_intensity=abs(politeness_score - 0.5) * 2,  # Distance from neutral
            sentiment_label=politeness_level,
            subjectivity=1 - formality_level,  # Informal = more subjective
            linguistic_complexity={
                'politeness_score': politeness_score,
                'formality_level': formality_level,
                'hedging_ratio': getattr(analysis_result, 'hedging_ratio', 0.0),
                'direct_request_ratio': getattr(analysis_result, 'direct_request_ratio', 0.0),
                'indirect_request_ratio': getattr(analysis_result, 'indirect_request_ratio', 0.0)
            }
        )

        # Build relationship dynamics
        communication_patterns = []
        if getattr(analysis_result, 'apology_count', 0) > 0:
            communication_patterns.append('apologetic')
        if getattr(analysis_result, 'gratitude_count', 0) > 0:
            communication_patterns.append('grateful')
        if getattr(analysis_result, 'face_threatening_acts_detected', False):
            communication_patterns.append('face_threatening')
        if getattr(analysis_result, 'hedging_phrases_count', 0) > 2:
            communication_patterns.append('hedging')

        intimacy_level = getattr(analysis_result, 'intimacy_level', 'semi_formal')
        power_dynamics = 'balanced'
        if politeness_score > 0.7:
            power_dynamics = 'deferential'
        elif politeness_score < 0.3:
            power_dynamics = 'dominant'

        relationship_dynamics = RelationshipDynamics(
            communication_patterns=communication_patterns,
            power_dynamics=power_dynamics,
            reciprocity_score=1 - getattr(analysis_result, 'politeness_imbalance', 0.0)
        )

        # Build detected patterns
        detected_patterns = []

        # Face-threatening acts
        fta_examples = getattr(analysis_result, 'face_threat_examples', [])
        for i, example in enumerate(fta_examples[:5]):
            pattern = DetectedPattern(
                pattern_id=f"fta_{i}",
                category="politeness",
                subcategory="face_threatening_act",
                matched_text=example[:100] if example else "",
                severity=0.6,
                confidence=0.7,
                description="Face-threatening act detected"
            )
            detected_patterns.append(pattern)

        # Politeness markers
        markers_found = getattr(analysis_result, 'politeness_markers_found', [])
        if markers_found:
            pattern = DetectedPattern(
                pattern_id="politeness_markers",
                category="politeness",
                subcategory="polite_expressions",
                matched_text=", ".join(markers_found[:5]),
                severity=0.2,
                confidence=0.8,
                description=f"Found {len(markers_found)} politeness markers"
            )
            detected_patterns.append(pattern)

        # Build speaker profiles
        speaker_politeness = getattr(analysis_result, 'speaker_politeness', {})
        speaker_formality = getattr(analysis_result, 'speaker_formality', {})
        speaker_profiles = {}

        all_speakers = set(speaker_politeness.keys()) | set(speaker_formality.keys())
        for speaker in all_speakers:
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                profile_specific_data={
                    'politeness_score': speaker_politeness.get(speaker, 0.5),
                    'formality_score': speaker_formality.get(speaker, 0.5),
                    'politeness_level': cls._classify_politeness(speaker_politeness.get(speaker, 0.5))
                }
            )

        # Risk assessment based on impoliteness and face threats
        fta_count = getattr(analysis_result, 'face_threatening_act_count', 0)
        impolite_count = getattr(analysis_result, 'impolite_marker_count', 0)
        disrespect_count = getattr(analysis_result, 'disrespect_markers_count', 0)

        risk_score = 0.05
        if fta_count > 0:
            risk_score += min(fta_count * 0.1, 0.3)
        if impolite_count > 0:
            risk_score += min(impolite_count * 0.05, 0.2)
        if disrespect_count > 0:
            risk_score += min(disrespect_count * 0.1, 0.3)

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=min(risk_score, 1.0),
            confidence=getattr(analysis_result, 'confidence', 0.5)
        )

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'politeness': politeness_score,
                'formality': formality_level,
                'respect': getattr(analysis_result, 'net_respect_score', 0.0)
            },
            primary_findings=[
                f"Politeness level: {politeness_level}",
                f"Formality: {formality_class}",
                f"Social distance: {intimacy_level}",
                f"Face-threatening acts: {fta_count}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 1
        )

        return UnifiedNLPOutput(
            analyzer_type="politeness_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            relationship_dynamics=relationship_dynamics,
            linguistic_analysis=linguistic_analysis,
            speaker_profiles=speaker_profiles,
            extensions={
                'request_count': getattr(analysis_result, 'request_count', 0),
                'apology_count': getattr(analysis_result, 'apology_count', 0),
                'gratitude_count': getattr(analysis_result, 'gratitude_count', 0),
                'mitigation_strategies': getattr(analysis_result, 'mitigation_strategies', []),
                'detailed_findings': getattr(analysis_result, 'detailed_findings', [])
            }
        )

    @staticmethod
    def _classify_politeness(score: float) -> str:
        """Classify politeness level from score"""
        if score < 0.2:
            return 'very_impolite'
        elif score < 0.4:
            return 'impolite'
        elif score < 0.6:
            return 'neutral'
        elif score < 0.8:
            return 'polite'
        else:
            return 'very_polite'


class TopicModelingAdapter(BaseAdapter):
    """
    Adapter for TopicModelingAnalyzer output.

    Maps topic analysis to conversation_analysis and extensions.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert TopicModelingAnalyzer output to UnifiedNLPOutput"""

        topics = getattr(analysis_result, 'topics', [])
        dominant_topic = getattr(analysis_result, 'dominant_topic', None)
        topic_shifts = getattr(analysis_result, 'topic_shifts', [])
        steering_detected = getattr(analysis_result, 'steering_detected', False)

        # Build conversation analysis
        progression_events = []
        for shift in topic_shifts[:10]:
            progression_events.append({
                'message_index': getattr(shift, 'message_index', 0),
                'event_type': 'topic_shift',
                'from_topic': getattr(shift, 'from_topic', ''),
                'to_topic': getattr(shift, 'to_topic', ''),
                'shift_type': getattr(shift, 'shift_type', 'natural'),
                'speaker': getattr(shift, 'initiating_speaker', '')
            })

        conversation_analysis = ConversationAnalysis(
            risk_trajectory='stable',
            progression_events=progression_events
        )

        # Build detected patterns
        detected_patterns = []

        # Topic patterns
        for topic in topics[:5]:
            pattern = DetectedPattern(
                pattern_id=f"topic_{topic.name}",
                category="topic_modeling",
                subcategory="topic_detection",
                matched_text=", ".join(topic.keywords[:5]),
                severity=0.2,
                confidence=topic.relevance_score if topic.relevance_score else 0.7,
                description=f"Topic detected: {topic.name} (frequency: {topic.frequency})"
            )
            detected_patterns.append(pattern)

        # Steering patterns
        if steering_detected:
            steering_intensity = getattr(analysis_result, 'steering_intensity', 0.0)
            pattern = DetectedPattern(
                pattern_id="conversation_steering",
                category="topic_modeling",
                subcategory="steering",
                matched_text="",
                severity=steering_intensity,
                confidence=0.7,
                description=f"Conversation steering detected (intensity: {steering_intensity:.2f})"
            )
            detected_patterns.append(pattern)

        # Taboo topics
        taboo_topics = getattr(analysis_result, 'taboo_topics_detected', [])
        for taboo in taboo_topics:
            pattern = DetectedPattern(
                pattern_id=f"taboo_{taboo}",
                category="topic_modeling",
                subcategory="sensitive_topic",
                matched_text=taboo,
                severity=0.5,
                confidence=0.7,
                description=f"Sensitive topic detected: {taboo}"
            )
            detected_patterns.append(pattern)

        # Build speaker profiles
        speaker_preferences = getattr(analysis_result, 'speaker_topic_preferences', {})
        topic_control = getattr(analysis_result, 'topic_control_by_speaker', {})
        speaker_profiles = {}

        for speaker in set(speaker_preferences.keys()) | set(topic_control.keys()):
            prefs = speaker_preferences.get(speaker, {})
            top_topics = sorted(prefs.items(), key=lambda x: x[1], reverse=True)[:3]

            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                profile_specific_data={
                    'top_topics': [t[0] for t in top_topics],
                    'topic_control': topic_control.get(speaker, 0.0),
                    'topic_mentions': sum(prefs.values())
                }
            )

        # Risk assessment
        risk_score = 0.05
        if steering_detected:
            risk_score += getattr(analysis_result, 'steering_intensity', 0.0) * 0.3
        if taboo_topics:
            risk_score += min(len(taboo_topics) * 0.1, 0.3)
        if getattr(analysis_result, 'quick_abandonment_count', 0) > 3:
            risk_score += 0.1  # Topic avoidance pattern

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=min(risk_score, 1.0),
            confidence=getattr(analysis_result, 'confidence', 0.5)
        )

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'topic_diversity': getattr(analysis_result, 'topic_diversity', 0.0),
                'topic_consistency': getattr(analysis_result, 'topic_consistency', 0.0),
                'topic_appropriateness': getattr(analysis_result, 'topic_appropriateness_score', 0.0)
            },
            primary_findings=[
                f"Dominant topic: {dominant_topic or 'None'}",
                f"Topics detected: {len(topics)}",
                f"Topic shifts: {len(topic_shifts)}",
                f"Steering detected: {steering_detected}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="topic_modeling_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            conversation_analysis=conversation_analysis,
            speaker_profiles=speaker_profiles,
            extensions={
                'topics': [{'name': t.name, 'frequency': t.frequency, 'keywords': t.keywords[:5]}
                          for t in topics[:10]],
                'topic_timeline': getattr(analysis_result, 'topic_timeline', [])[:20],
                'avoided_topics': getattr(analysis_result, 'avoided_topics', []),
                'taboo_topics': taboo_topics,
                'shift_frequency': getattr(analysis_result, 'shift_frequency', 0.0)
            }
        )


class CulturalContextAdapter(BaseAdapter):
    """
    Adapter for CulturalContextAnalyzer output.

    Maps cultural analysis to linguistic_analysis and extensions.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert CulturalContextAnalyzer output to UnifiedNLPOutput"""

        # Handle CulturalAnalysis dataclass
        primary_lang = getattr(analysis_result, 'primary_language', None)
        if primary_lang:
            language = primary_lang.language if hasattr(primary_lang, 'language') else 'unknown'
            language_confidence = primary_lang.confidence if hasattr(primary_lang, 'confidence') else 0.0
        else:
            language = 'unknown'
            language_confidence = 0.0

        formality_level = getattr(analysis_result, 'formality_level', 'neutral')
        age_group = getattr(analysis_result, 'age_group', 'unknown')
        dialect = getattr(analysis_result, 'dialect_detected', 'standard')
        appropriateness = getattr(analysis_result, 'cultural_appropriateness', 'appropriate')

        # Build linguistic analysis
        linguistic_analysis = LinguisticAnalysis(
            linguistic_complexity={
                'formality_level': 0.8 if formality_level == 'formal' else (0.2 if formality_level == 'very_casual' else 0.5),
                'idiom_count': getattr(analysis_result, 'idiom_count', 0),
                'slang_count': getattr(analysis_result, 'slang_count', 0),
                'code_switching_instances': getattr(analysis_result, 'code_switching_instances', 0),
                'cultural_references': getattr(analysis_result, 'cultural_references', 0)
            }
        )

        # Build detected patterns
        detected_patterns = []
        cultural_markers = getattr(analysis_result, 'cultural_markers', [])

        for i, marker in enumerate(cultural_markers[:15]):
            pattern = DetectedPattern(
                pattern_id=f"cultural_{marker.marker_type}_{i}",
                category="cultural_context",
                subcategory=marker.marker_type,
                matched_text=marker.matched_text,
                severity=0.2,
                confidence=marker.confidence,
                position={'start': marker.position},
                description=f"{marker.marker_type}: {marker.detected_item} ({marker.cultural_origin})"
            )
            detected_patterns.append(pattern)

        # Appropriateness pattern
        if appropriateness != 'appropriate':
            severity = 0.8 if appropriateness == 'offensive' else 0.5
            pattern = DetectedPattern(
                pattern_id="cultural_appropriateness",
                category="cultural_context",
                subcategory="appropriateness",
                matched_text="",
                severity=severity,
                confidence=0.7,
                description=f"Cultural appropriateness: {appropriateness}"
            )
            detected_patterns.append(pattern)

        # Risk assessment
        risk_score = 0.05
        if appropriateness == 'offensive':
            risk_score = 0.7
        elif appropriateness == 'potentially_offensive':
            risk_score = 0.4
        if not getattr(analysis_result, 'tone_cultural_fit', True):
            risk_score += 0.1

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=min(risk_score, 1.0),
            confidence=language_confidence
        )

        # Recommendations as findings
        recommendations = getattr(analysis_result, 'recommendations', [])

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'language_confidence': language_confidence,
                'cultural_appropriateness': 1.0 if appropriateness == 'appropriate' else 0.5,
                'formality': 0.8 if formality_level == 'formal' else 0.5
            },
            primary_findings=[
                f"Primary language: {language}",
                f"Age group: {age_group}",
                f"Formality: {formality_level}",
                f"Dialect: {dialect}",
                f"Cultural appropriateness: {appropriateness}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 1
        )

        return UnifiedNLPOutput(
            analyzer_type="cultural_context_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            linguistic_analysis=linguistic_analysis,
            extensions={
                'primary_language': language,
                'secondary_languages': [l.language for l in getattr(analysis_result, 'secondary_languages', [])],
                'age_group': age_group,
                'estimated_age_range': getattr(analysis_result, 'estimated_age_range', (0, 0)),
                'dialect': dialect,
                'multilingual_fluency': getattr(analysis_result, 'multilingual_fluency', 'unknown'),
                'communication_style': getattr(analysis_result, 'communication_style', 'unknown'),
                'cultural_humility_score': getattr(analysis_result, 'cultural_humility_score', 0.0),
                'recommendations': recommendations
            }
        )


class EmpathAdapter(BaseAdapter):
    """
    Adapter for EmpathAnalyzer output.

    Maps Empath psychological and topical analysis to unified schema.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert EmpathAnalyzer output to UnifiedNLPOutput"""

        # Handle both EmpathResult and ConversationEmpath
        is_conversation = hasattr(analysis_result, 'overall_themes')

        if is_conversation:
            # ConversationEmpath result
            emotional_intensity = 0.0
            risk_indicators = 0.0
            dominant_category = getattr(analysis_result, 'dominant_emotion', None)
            dominant_topic = getattr(analysis_result, 'dominant_topic', None)
            overall_themes = getattr(analysis_result, 'overall_themes', [])
            trajectory = getattr(analysis_result, 'emotional_trajectory', 'stable')
            risk_progression = getattr(analysis_result, 'risk_progression', [])

            if risk_progression:
                risk_indicators = sum(risk_progression) / len(risk_progression)
        else:
            # EmpathResult (single text)
            emotional_intensity = getattr(analysis_result, 'emotional_intensity', 0.0)
            risk_indicators = getattr(analysis_result, 'risk_indicators', 0.0)
            dominant_category = getattr(analysis_result, 'dominant_category', None)
            dominant_topic = None
            overall_themes = []
            trajectory = 'stable'

        # Build linguistic analysis
        top_emotional = getattr(analysis_result, 'top_emotional', [])
        dominant_emotions = [cat for cat, _ in top_emotional[:5]] if top_emotional else []

        linguistic_analysis = LinguisticAnalysis(
            emotional_intensity=emotional_intensity,
            dominant_emotions=dominant_emotions,
            sentiment_label=dominant_category or 'neutral'
        )

        # Build conversation analysis if applicable
        conversation_analysis = None
        if is_conversation:
            theme_shifts = getattr(analysis_result, 'theme_shifts', [])
            progression_events = []
            for shift in theme_shifts[:10]:
                progression_events.append({
                    'message_index': shift.get('index', 0),
                    'event_type': 'theme_shift',
                    'from_theme': shift.get('from_theme', ''),
                    'to_theme': shift.get('to_theme', ''),
                    'magnitude': shift.get('magnitude', 0.0)
                })

            conversation_analysis = ConversationAnalysis(
                risk_trajectory=trajectory,
                progression_events=progression_events
            )

        # Build detected patterns from top categories
        detected_patterns = []

        # Emotional patterns
        for cat, score in top_emotional[:5] if top_emotional else []:
            pattern = DetectedPattern(
                pattern_id=f"empath_emotion_{cat}",
                category="empath_analysis",
                subcategory="emotion",
                matched_text=cat,
                severity=score,
                confidence=0.7,
                description=f"Emotional category: {cat} (score: {score:.3f})"
            )
            detected_patterns.append(pattern)

        # Risk patterns
        top_risk = getattr(analysis_result, 'top_risk', [])
        for cat, score in top_risk[:3] if top_risk else []:
            if score > 0.1:  # Only significant risk indicators
                pattern = DetectedPattern(
                    pattern_id=f"empath_risk_{cat}",
                    category="empath_analysis",
                    subcategory="risk",
                    matched_text=cat,
                    severity=score,
                    confidence=0.7,
                    requires_immediate_action=score > 0.5,
                    description=f"Risk indicator: {cat} (score: {score:.3f})"
                )
                detected_patterns.append(pattern)

        # Build speaker profiles for conversation
        speaker_profiles = {}
        if is_conversation:
            speaker_data = getattr(analysis_result, 'speaker_profiles', {})
            for speaker, profile in speaker_data.items():
                speaker_profiles[speaker] = SpeakerProfile(
                    speaker_name=speaker,
                    message_count=profile.get('message_count', 0),
                    profile_specific_data={
                        'top_themes': profile.get('top_themes', []),
                        'avg_emotional_intensity': profile.get('avg_emotional_intensity', 0.0),
                        'avg_risk_score': profile.get('avg_risk_score', 0.0),
                        'theme_diversity': profile.get('theme_diversity', 0)
                    }
                )

        # Risk assessment
        risk_score = risk_indicators
        if trajectory == 'escalating':
            risk_score = min(risk_score + 0.2, 1.0)
        elif trajectory == 'volatile':
            risk_score = min(risk_score + 0.1, 1.0)

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score),
            overall_score=risk_score,
            confidence=0.7,
            risk_trajectory=trajectory
        )

        # Findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={
                'emotional_intensity': emotional_intensity,
                'risk_indicators': risk_indicators,
                'social_complexity': getattr(analysis_result, 'social_complexity', 0.0)
            },
            primary_findings=[
                f"Dominant category: {dominant_category or 'None'}",
                f"Emotional intensity: {emotional_intensity:.2f}",
                f"Risk indicators: {risk_indicators:.2f}",
                f"Active categories: {getattr(analysis_result, 'active_categories', 0)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 1
        )

        return UnifiedNLPOutput(
            analyzer_type="empath_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            linguistic_analysis=linguistic_analysis,
            conversation_analysis=conversation_analysis,
            speaker_profiles=speaker_profiles,
            extensions={
                'all_categories': dict(getattr(analysis_result, 'all_categories', {})),
                'conversation_topics': getattr(analysis_result, 'conversation_topics', []) if is_conversation else [],
                'overall_themes': overall_themes[:10] if overall_themes else [],
                'emotional_trajectory': trajectory
            }
        )


class AttachmentStyleAdapter(BaseAdapter):
    """Adapter for AttachmentStyleAnalyzer output"""

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert AttachmentStyleAnalyzer output to UnifiedNLPOutput"""

        indicators_by_speaker = analysis_result.get('indicators_by_speaker', {})
        attachment_profiles = analysis_result.get('attachment_profiles', {})

        # Build detected patterns
        detected_patterns = []
        for speaker, indicators in indicators_by_speaker.items():
            for ind in indicators:
                pattern = DetectedPattern(
                    pattern_id=f"attachment_{ind.indicator_type}_{ind.message_index}",
                    category="attachment",
                    subcategory=ind.indicator_type,
                    matched_text=ind.text_segment[:100] if ind.text_segment else "",
                    context_text=ind.text_segment,
                    severity=0.5,  # Attachment is not inherently severe
                    confidence=ind.confidence,
                    message_index=ind.message_index,
                    speaker=speaker,
                    clinical_framework=f"ECR-R: {ind.ecr_r_dimension}" if hasattr(ind, 'ecr_r_dimension') else "Attachment Theory"
                )
                detected_patterns.append(pattern)

        # Build relationship dynamics
        primary_style = "unknown"
        attachment_scores = {}
        for profile in attachment_profiles.values():
            primary_style = getattr(profile, 'primary_style', 'unknown')
            attachment_scores = {
                "secure": getattr(profile, 'secure_score', 0),
                "anxious": getattr(profile, 'anxious_score', 0),
                "avoidant": getattr(profile, 'avoidant_score', 0),
                "disorganized": getattr(profile, 'disorganized_score', 0)
            }
            break  # Use first profile for overall

        relationship_dynamics = RelationshipDynamics(
            attachment_style=primary_style,
            attachment_scores=attachment_scores
        )

        # Clinical scales
        clinical_indicators = ClinicalIndicators(
            clinical_scales=ClinicalScales(
                ecr_r_anxiety=max(
                    (getattr(p, 'ecr_r_anxiety', 0) for p in attachment_profiles.values()),
                    default=0
                ),
                ecr_r_avoidance=max(
                    (getattr(p, 'ecr_r_avoidance', 0) for p in attachment_profiles.values()),
                    default=0
                )
            )
        )

        # Risk is based on insecure attachment
        insecurity = 1 - attachment_scores.get('secure', 0.5)
        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(insecurity * 0.5),
            overall_score=insecurity * 0.5,
            confidence=0.6
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=attachment_scores,
            primary_findings=[
                f"Primary attachment style: {primary_style}",
                f"Indicators detected: {len(detected_patterns)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns)
        )

        return UnifiedNLPOutput(
            analyzer_type="attachment_style_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            clinical_indicators=clinical_indicators,
            relationship_dynamics=relationship_dynamics
        )

class EmotionalRegulationAdapter(BaseAdapter):
    """
    Adapter for EmotionalRegulationTracker output.

    Converts RegulationProfile and EmotionalEvent dataclasses
    to UnifiedNLPOutput format with DBT skills alignment.
    """

    DBT_SKILL_MAP = {
        'self_soothing': 'DBT Distress Tolerance',
        'de_escalation': 'DBT Emotion Regulation',
        'recovery': 'DBT Mindfulness',
        'volatility': 'DBT Emotion Regulation Target',
        'escalation': 'DBT Crisis Intervention',
        'flooding': 'DBT Distress Tolerance - TIPP Skills'
    }

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert EmotionalRegulationTracker output to UnifiedNLPOutput."""
        emotional_events_by_speaker = analysis_result.get('emotional_events_by_speaker', {})
        regulation_profiles = analysis_result.get('regulation_profiles', {})
        emotion_trajectories = analysis_result.get('emotion_trajectories', {})

        detected_patterns = []
        all_severities = []
        all_confidences = []

        for speaker, events in emotional_events_by_speaker.items():
            for event in events:
                severity_map = {
                    'flooding': 0.9, 'escalation': 0.7, 'volatility': 0.6,
                    'de_escalation': 0.3, 'recovery': 0.2, 'regulation_attempt': 0.4
                }
                severity_score = severity_map.get(event.event_type, 0.5)
                all_severities.append(severity_score)
                all_confidences.append(0.75)

                pattern = DetectedPattern(
                    pattern_id=f"emotion_{event.event_type}_{event.message_index}",
                    category="emotional_regulation",
                    subcategory=event.event_type,
                    matched_text=event.text_segment[:100] if event.text_segment else "",
                    context_text=event.text_segment,
                    severity=severity_score,
                    confidence=0.75,
                    message_index=event.message_index,
                    speaker=speaker,
                    clinical_framework=cls.DBT_SKILL_MAP.get(event.event_type, "Emotion Regulation Theory"),
                    supporting_evidence=[
                        f"Emotional tone: {event.emotional_tone}",
                        f"Emotion level: {event.emotion_level:.2f}"
                    ] + ([f"Strategy: {event.regulation_strategy}"] if event.regulation_strategy else []),
                    requires_immediate_action=event.event_type == 'flooding',
                    description=f"Emotional event: {event.event_type.replace('_', ' ').title()}"
                )
                detected_patterns.append(pattern)

        max_severity = max(all_severities) if all_severities else 0.0
        avg_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0

        flooding_count = sum(
            1 for patterns in emotional_events_by_speaker.values()
            for event in patterns if event.event_type == 'flooding'
        )
        requires_immediate = flooding_count > 0

        max_volatility = max((p.overall_volatility for p in regulation_profiles.values()), default=0.0)
        max_escalation_risk = max((p.escalation_risk for p in regulation_profiles.values()), default=0.0)

        overall_score = cls.calculate_overall_risk(len(detected_patterns), max_severity, avg_confidence)
        overall_score = max(overall_score, max_volatility * 0.6, max_escalation_risk * 0.7)
        if requires_immediate:
            overall_score = max(overall_score, 0.75)

        risk_trajectory = "stable"
        for trajectory in emotion_trajectories.values():
            if len(trajectory) >= 3:
                trend = trajectory[-1] - trajectory[0]
                if trend > 0.2:
                    risk_trajectory = "escalating"
                elif trend < -0.2:
                    risk_trajectory = "de-escalating"

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score),
            overall_score=overall_score,
            confidence=avg_confidence,
            requires_immediate_action=requires_immediate,
            estimated_urgency="hours" if requires_immediate else ("days" if overall_score > 0.5 else "weeks"),
            risk_trajectory=risk_trajectory
        )

        clinical_indicators = ClinicalIndicators()
        for speaker, profile in regulation_profiles.items():
            # ClinicalScales doesn't have emotion regulation fields, so we store in dsm5_criteria
            clinical_indicators.dsm5_criteria[f"dbt_skills_{speaker}"] = {
                "criterion_code": "DBT_SKILLS",
                "criterion_name": "DBT Skills Utilization",
                "severity": "low" if profile.dbt_skills_utilization < 0.3 else (
                    "moderate" if profile.dbt_skills_utilization < 0.6 else "high"
                ),
                "indicators_present": sum([
                    profile.dbt_mindfulness_indicators, profile.dbt_distress_tolerance_markers,
                    profile.dbt_emotion_regulation_skills, profile.dbt_interpersonal_effectiveness
                ]),
                "skill_breakdown": {
                    "mindfulness": profile.dbt_mindfulness_indicators,
                    "distress_tolerance": profile.dbt_distress_tolerance_markers,
                    "emotion_regulation": profile.dbt_emotion_regulation_skills,
                    "interpersonal_effectiveness": profile.dbt_interpersonal_effectiveness
                }
            }
            # Store emotion regulation metrics in icd11_dimensions
            clinical_indicators.icd11_dimensions[f"emotional_volatility_{speaker}"] = profile.overall_volatility
            clinical_indicators.icd11_dimensions[f"regulation_capacity_{speaker}"] = profile.regulation_success_rate

        recommendations = cls._build_regulation_recommendations(regulation_profiles, requires_immediate)

        speaker_profiles = {}
        for speaker, profile in regulation_profiles.items():
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker,
                pattern_count=profile.total_regulation_attempts + profile.flooding_indicators,
                risk_level=normalize_risk_level(
                    "high" if profile.overall_volatility > 0.6 else (
                        "moderate" if profile.overall_volatility > 0.3 else "low"
                    )
                ),
                primary_concerns=[
                    f"Volatility: {profile.overall_volatility:.2f}",
                    f"Escalation risk: {profile.escalation_risk:.2f}",
                    f"Regulation success: {profile.regulation_success_rate:.2f}"
                ],
                profile_specific_data={
                    "overall_volatility": profile.overall_volatility,
                    "mood_swing_frequency": profile.mood_swing_frequency,
                    "emotional_baseline": profile.emotional_baseline,
                    "peak_emotion_level": profile.peak_emotion_level,
                    "recovery_capability": profile.recovery_capability,
                    "self_soothing_competence": profile.self_soothing_competence,
                    "escalation_risk": profile.escalation_risk,
                    "flooding_indicators": profile.flooding_indicators,
                    "regulation_success_rate": profile.regulation_success_rate,
                    "emotional_flexibility": profile.emotional_flexibility,
                    "emotional_granularity": profile.emotional_granularity,
                    "alexithymia_score": profile.alexithymia_score,
                    "affect_tolerance": profile.affect_tolerance,
                    "window_of_tolerance_width": profile.window_of_tolerance_width,
                    "arousal_dysregulation": profile.arousal_dysregulation,
                    "coping_strategies": profile.coping_strategies
                }
            )

        category_scores = {}
        for profile in regulation_profiles.values():
            category_scores["volatility"] = max(category_scores.get("volatility", 0), profile.overall_volatility)
            category_scores["escalation_risk"] = max(category_scores.get("escalation_risk", 0), profile.escalation_risk)
            category_scores["regulation_capacity"] = max(category_scores.get("regulation_capacity", 0), profile.regulation_success_rate)
            category_scores["self_soothing"] = max(category_scores.get("self_soothing", 0), profile.self_soothing_competence)

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=category_scores,
            primary_findings=[
                f"Emotional events detected across {len(regulation_profiles)} speaker(s)",
                f"Maximum volatility: {max_volatility:.2f}",
                f"Risk trajectory: {risk_trajectory}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        conversation_analysis = ConversationAnalysis(
            risk_trajectory=risk_trajectory,
            progression_events=[
                {"message_index": event.message_index, "event_type": event.event_type,
                 "emotion_level": event.emotion_level, "emotional_tone": event.emotional_tone}
                for events in emotional_events_by_speaker.values()
                for event in events[:20]
            ]
        )

        return UnifiedNLPOutput(
            analyzer_type="emotional_regulation_tracker",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            clinical_indicators=clinical_indicators,
            recommendations=recommendations,
            speaker_profiles=speaker_profiles,
            conversation_analysis=conversation_analysis,
            extensions={"emotion_trajectories": {speaker: traj[:50] for speaker, traj in emotion_trajectories.items()}}
        )

    @classmethod
    def _build_regulation_recommendations(cls, profiles: Dict[str, Any], requires_immediate: bool) -> Recommendations:
        """Build emotion regulation recommendations based on DBT framework"""
        immediate_actions = []
        if requires_immediate:
            immediate_actions = [
                "Implement TIPP skills (Temperature, Intense exercise, Paced breathing, Progressive relaxation)",
                "Assess for immediate safety concerns",
                "Consider crisis intervention if flooding persists"
            ]

        interventions = [
            TherapeuticIntervention(intervention="DBT Emotion Regulation Skills Training", modality="DBT", target="Emotion regulation capacity"),
            TherapeuticIntervention(intervention="Mindfulness-Based Stress Reduction (MBSR)", modality="Mindfulness", target="Emotional awareness and acceptance"),
            TherapeuticIntervention(intervention="Distress Tolerance Skills", modality="DBT", target="Crisis survival strategies")
        ]

        for profile in profiles.values():
            if profile.alexithymia_score > 0.5:
                interventions.append(TherapeuticIntervention(intervention="Emotional Literacy Training", modality="Psychoeducation", target="Emotional identification and labeling"))
            if profile.overall_volatility > 0.6:
                interventions.append(TherapeuticIntervention(intervention="Opposite Action Technique", modality="DBT", target="Emotional intensity reduction"))

        return Recommendations(
            immediate_actions=immediate_actions,
            therapeutic_interventions=interventions,
            safety_planning=["Identify personal emotional triggers", "Develop personalized coping strategies toolkit", "Create emotion regulation plan for high-intensity moments"],
            monitoring_frequency="daily" if requires_immediate else "weekly",
            crisis_resources=DEFAULT_CRISIS_RESOURCES,
            protective_factors_to_strengthen=["Self-soothing skills", "Emotional awareness", "Support network utilization"]
        )


# =============================================================================
# BEHAVIORAL ANALYZER ADAPTERS
# =============================================================================

class LoveBombingAdapter(BaseAdapter):
    """Adapter for LoveBombingDetector output. Maps to relationship_dynamics."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            markers = getattr(analysis_result, 'markers', [])
            overall_score = getattr(analysis_result, 'overall_love_bomb_score', 0.0)
            risk_level = getattr(analysis_result, 'love_bomb_risk_level', 'none')
            is_love_bombing = getattr(analysis_result, 'is_love_bombing', False)
            red_flags = getattr(analysis_result, 'red_flags', [])
            flattery_score = getattr(analysis_result, 'excessive_flattery_score', 0.0)
            future_faking_score = getattr(analysis_result, 'future_faking_score', 0.0)
            possessive_score = getattr(analysis_result, 'possessive_language_score', 0.0)
        else:
            markers = analysis_result.get('markers', [])
            overall_score = analysis_result.get('overall_love_bomb_score', 0.0)
            risk_level = analysis_result.get('love_bomb_risk_level', 'none')
            is_love_bombing = analysis_result.get('is_love_bombing', False)
            red_flags = analysis_result.get('red_flags', [])
            flattery_score = analysis_result.get('excessive_flattery_score', 0.0)
            future_faking_score = analysis_result.get('future_faking_score', 0.0)
            possessive_score = analysis_result.get('possessive_language_score', 0.0)

        detected_patterns = []
        for marker in markers:
            cat = getattr(marker, 'category', 'unknown') if hasattr(marker, '__dict__') else marker.get('category', 'unknown')
            matched = getattr(marker, 'matched_text', '') if hasattr(marker, '__dict__') else marker.get('matched_text', '')
            sev = getattr(marker, 'severity', 0.5) if hasattr(marker, '__dict__') else marker.get('severity', 0.5)
            conf = getattr(marker, 'confidence', 0.7) if hasattr(marker, '__dict__') else marker.get('confidence', 0.7)
            pos = getattr(marker, 'position', 0) if hasattr(marker, '__dict__') else marker.get('position', 0)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"love_bomb_{cat}_{pos}", category="love_bombing", subcategory=cat,
                matched_text=matched, severity=sev, confidence=conf, position={"start": pos},
                clinical_framework="Idealization/Devaluation Pattern",
                requires_immediate_action=possessive_score > 0.7
            ))

        category_scores = {"flattery": flattery_score, "future_faking": future_faking_score, "possessiveness": possessive_score}
        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall_score, confidence=0.75,
            requires_immediate_action=possessive_score > 0.7 or overall_score > 0.8
        )
        relationship_dynamics = RelationshipDynamics(
            power_dynamics="imbalanced" if is_love_bombing else "unknown",
            communication_patterns=["excessive_flattery", "future_faking"] if is_love_bombing else [],
            abuse_indicators=[{"type": "love_bombing", "severity": overall_score}] if is_love_bombing else []
        )
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=red_flags or [f"Love bombing score: {overall_score:.2f}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="love_bombing_detector", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            extensions={"is_love_bombing": is_love_bombing, "red_flags": red_flags}
        )


class PowerDynamicsAdapter(BaseAdapter):
    """Adapter for PowerDynamicsAnalyzer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            power_score = getattr(analysis_result, 'power_score', 0.0)
            control_level = getattr(analysis_result, 'control_level', 'unknown')
            dominance_patterns = getattr(analysis_result, 'dominance_patterns', [])
            submission_patterns = getattr(analysis_result, 'submission_patterns', [])
            relative_power = getattr(analysis_result, 'relative_power', {})
            power_imbalance = getattr(analysis_result, 'power_imbalance_score', 0.0)
            confidence = getattr(analysis_result, 'confidence', 0.5)
        else:
            power_score = analysis_result.get('power_score', 0.0)
            control_level = analysis_result.get('control_level', 'unknown')
            dominance_patterns = analysis_result.get('dominance_patterns', [])
            submission_patterns = analysis_result.get('submission_patterns', [])
            relative_power = analysis_result.get('relative_power', {})
            power_imbalance = analysis_result.get('power_imbalance_score', 0.0)
            confidence = analysis_result.get('confidence', 0.5)

        detected_patterns = []
        for i, pat in enumerate(dominance_patterns):
            detected_patterns.append(DetectedPattern(
                pattern_id=f"dominance_{pat}_{i}", category="power_dynamics", subcategory="dominance",
                matched_text=pat, severity=0.6 if control_level in ['high', 'excessive'] else 0.4, confidence=confidence
            ))
        for i, pat in enumerate(submission_patterns):
            detected_patterns.append(DetectedPattern(
                pattern_id=f"submission_{pat}_{i}", category="power_dynamics", subcategory="submission",
                matched_text=pat, severity=0.5, confidence=confidence
            ))

        risk_score = power_imbalance * 0.7
        if control_level == 'excessive': risk_score = max(risk_score, 0.7)
        risk_assessment = RiskAssessment(risk_level=cls.score_to_risk_level(risk_score), overall_score=risk_score,
                                          confidence=confidence, requires_immediate_action=control_level == 'excessive')
        relationship_dynamics = RelationshipDynamics(
            power_dynamics="significantly_imbalanced" if power_imbalance > 0.5 else "balanced",
            communication_patterns=dominance_patterns[:5] + submission_patterns[:5]
        )
        speaker_profiles = {}
        for speaker, power in relative_power.items():
            pv = power if isinstance(power, (int, float)) else power.get('dominance_score', 0)
            speaker_profiles[speaker] = SpeakerProfile(speaker_name=speaker,
                profile_specific_data={"relative_power": pv, "role": "dominant" if pv > 0.3 else "submissive" if pv < -0.3 else "balanced"})
        category_scores = {"dominance": len(dominance_patterns) / max(len(dominance_patterns) + len(submission_patterns), 1),
                          "control": {"low": 0.1, "moderate": 0.4, "high": 0.7, "excessive": 0.9}.get(control_level, 0.3)}
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Power score: {power_score:.2f}", f"Control level: {control_level}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="power_dynamics_analyzer", processing_metadata=processing_metadata, findings=findings,
            risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics, speaker_profiles=speaker_profiles,
            extensions={"power_score": power_score, "control_level": control_level}
        )


class ConflictResolutionAdapter(BaseAdapter):
    """Adapter for ConflictResolutionAnalyzer output with Gottman Method indicators."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            conflict_markers = getattr(analysis_result, 'conflict_markers', [])
            criticism_score = getattr(analysis_result, 'criticism_score', 0.0)
            contempt_score = getattr(analysis_result, 'contempt_score', 0.0)
            defensiveness_score = getattr(analysis_result, 'defensiveness_score', 0.0)
            stonewalling_score = getattr(analysis_result, 'stonewalling_score', 0.0)
            overall_conflict_score = getattr(analysis_result, 'overall_conflict_score', 0.0)
            relationship_health = getattr(analysis_result, 'estimated_relationship_health', 'unknown')
            recommended_interventions = getattr(analysis_result, 'recommended_interventions', [])
        else:
            conflict_markers = analysis_result.get('conflict_markers', [])
            criticism_score = analysis_result.get('criticism_score', 0.0)
            contempt_score = analysis_result.get('contempt_score', 0.0)
            defensiveness_score = analysis_result.get('defensiveness_score', 0.0)
            stonewalling_score = analysis_result.get('stonewalling_score', 0.0)
            overall_conflict_score = analysis_result.get('overall_conflict_score', 0.0)
            relationship_health = analysis_result.get('estimated_relationship_health', 'unknown')
            recommended_interventions = analysis_result.get('recommended_interventions', [])

        detected_patterns = []
        for marker in conflict_markers:
            cat = getattr(marker, 'category', 'unknown') if hasattr(marker, '__dict__') else marker.get('category', 'unknown')
            matched = getattr(marker, 'matched_text', '') if hasattr(marker, '__dict__') else marker.get('matched_text', '')
            sev = getattr(marker, 'severity', 0.5) if hasattr(marker, '__dict__') else marker.get('severity', 0.5)
            pos = getattr(marker, 'position', 0) if hasattr(marker, '__dict__') else marker.get('position', 0)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"conflict_{cat}_{pos}", category="conflict_pattern", subcategory=cat,
                matched_text=matched, severity=sev, confidence=0.75, clinical_framework="Gottman Four Horsemen"
            ))

        category_scores = {"criticism": criticism_score, "contempt": contempt_score,
                          "defensiveness": defensiveness_score, "stonewalling": stonewalling_score}
        risk_score = overall_conflict_score
        if contempt_score > 0.6: risk_score = max(risk_score, 0.75)
        risk_assessment = RiskAssessment(risk_level=cls.score_to_risk_level(risk_score), overall_score=risk_score,
                                          confidence=0.8, requires_immediate_action=contempt_score > 0.7)
        comm_patterns = [h for h, s in [("criticism", criticism_score), ("contempt", contempt_score),
                                         ("defensiveness", defensiveness_score), ("stonewalling", stonewalling_score)] if s > 0.5]
        relationship_dynamics = RelationshipDynamics(power_dynamics="conflicted" if overall_conflict_score > 0.5 else "unknown",
                                                      communication_patterns=comm_patterns)
        recommendations = None
        if recommended_interventions:
            recommendations = Recommendations(
                immediate_actions=[r for r in recommended_interventions if "URGENT" in r or "CRITICAL" in r],
                therapeutic_interventions=[TherapeuticIntervention(intervention=r, modality="Gottman Method", target="Conflict resolution")
                                           for r in recommended_interventions[:5]],
                monitoring_frequency="weekly" if relationship_health == 'critical' else "as_needed"
            )
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Relationship health: {relationship_health}", f"Conflict score: {overall_conflict_score:.2f}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="conflict_resolution_analyzer", processing_metadata=processing_metadata, findings=findings,
            risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics, recommendations=recommendations,
            extensions={"four_horsemen_scores": category_scores, "relationship_health": relationship_health}
        )


class ReciprocityAdapter(BaseAdapter):
    """Adapter for ReciprocityAnalyzer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            overall_score = getattr(analysis_result, 'overall_reciprocity_score', 0.0)
            reciprocity_health = getattr(analysis_result, 'reciprocity_health', 'unknown')
            dominant_participant = getattr(analysis_result, 'dominant_participant', None)
            exploitation_risk = getattr(analysis_result, 'exploitation_risk', 0.0)
            relationship_risk = getattr(analysis_result, 'relationship_risk', 0.0)
            one_sided = getattr(analysis_result, 'one_sided_investment', False)
            metrics = getattr(analysis_result, 'metrics', [])
        else:
            overall_score = analysis_result.get('overall_reciprocity_score', 0.0)
            reciprocity_health = analysis_result.get('reciprocity_health', 'unknown')
            dominant_participant = analysis_result.get('dominant_participant')
            exploitation_risk = analysis_result.get('exploitation_risk', 0.0)
            relationship_risk = analysis_result.get('relationship_risk', 0.0)
            one_sided = analysis_result.get('one_sided_investment', False)
            metrics = analysis_result.get('metrics', [])

        detected_patterns = []
        category_scores = {}
        for i, metric in enumerate(metrics):
            mt = getattr(metric, 'metric_type', 'unknown') if hasattr(metric, '__dict__') else metric.get('metric_type', 'unknown')
            bl = getattr(metric, 'balance_level', 'unknown') if hasattr(metric, '__dict__') else metric.get('balance_level', 'unknown')
            if bl != 'balanced':
                sev = {"slightly_imbalanced": 0.3, "imbalanced": 0.6, "severely_imbalanced": 0.85}.get(bl, 0.5)
                detected_patterns.append(DetectedPattern(
                    pattern_id=f"reciprocity_{mt}_{i}", category="reciprocity", subcategory=mt,
                    matched_text=f"{mt} imbalance", severity=sev, confidence=0.75,
                    clinical_framework="Relational Equity Theory"
                ))
            category_scores[mt] = 1.0 - sev if bl != 'balanced' else 1.0

        risk_score = max(relationship_risk, exploitation_risk)
        risk_assessment = RiskAssessment(risk_level=cls.score_to_risk_level(risk_score), overall_score=risk_score,
                                          confidence=0.7, requires_immediate_action=exploitation_risk > 0.7,
                                          risk_factors=[RiskFactor(factor="One-sided investment", severity=0.7, evidence="Detected")] if one_sided else [])
        relationship_dynamics = RelationshipDynamics(reciprocity_score=overall_score,
                                                      power_dynamics="imbalanced" if dominant_participant else "balanced")
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Reciprocity health: {reciprocity_health}", f"Exploitation risk: {exploitation_risk:.2f}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="reciprocity_analyzer", processing_metadata=processing_metadata, findings=findings,
            risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            extensions={"dominant_participant": dominant_participant, "one_sided_investment": one_sided}
        )


class CoercionTacticsAdapter(BaseAdapter):
    """Adapter for CoercionTacticsAnalyzer output using Duluth Model framework."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'patterns_found'):
            patterns = analysis_result.patterns_found
            category_scores = analysis_result.category_scores
            overall_score = analysis_result.overall_score
            risk_level = analysis_result.risk_level
            primary_concern = analysis_result.primary_concern
            power_control_intensity = analysis_result.power_control_intensity
            duluth_wheels = analysis_result.duluth_model_wheels
            isolation = analysis_result.isolation_indicators
            economic = analysis_result.economic_control
            surveillance = analysis_result.surveillance_detected
            threats = analysis_result.threat_patterns
            intimidation = analysis_result.intimidation_markers
        else:
            patterns = analysis_result.get('patterns_found', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_concern = analysis_result.get('primary_concern')
            power_control_intensity = analysis_result.get('power_control_intensity', 0.0)
            duluth_wheels = analysis_result.get('duluth_model_wheels', [])
            isolation = analysis_result.get('isolation_indicators', False)
            economic = analysis_result.get('economic_control', False)
            surveillance = analysis_result.get('surveillance_detected', False)
            threats = analysis_result.get('threat_patterns', False)
            intimidation = analysis_result.get('intimidation_markers', False)

        detected_patterns = []
        for i, p in enumerate(patterns):
            sub = getattr(p, 'subcategory', '') if hasattr(p, 'subcategory') else p.get('subcategory', '')
            matched = getattr(p, 'matched_text', '') if hasattr(p, 'matched_text') else p.get('matched_text', '')
            sev = getattr(p, 'severity', 0.5) if hasattr(p, 'severity') else p.get('severity', 0.5)
            conf = getattr(p, 'confidence', 0.7) if hasattr(p, 'confidence') else p.get('confidence', 0.7)
            tactic = getattr(p, 'tactic_type', '') if hasattr(p, 'tactic_type') else p.get('tactic_type', '')
            desc = getattr(p, 'description', '') if hasattr(p, 'description') else p.get('description', '')
            detected_patterns.append(DetectedPattern(
                pattern_id=f"coercion_{sub}_{tactic}_{i}", category="coercion", subcategory=sub,
                matched_text=matched, severity=sev, confidence=conf,
                clinical_framework="Duluth Model Power and Control",
                description=desc, requires_immediate_action=sev >= 0.9 or sub == "threats"
            ))

        risk_factors = []
        if threats:
            risk_factors.append(RiskFactor(factor="Threats detected", severity=0.9, evidence="Threat language present"))
        if intimidation:
            risk_factors.append(RiskFactor(factor="Intimidation", severity=0.85, evidence="Intimidation patterns detected"))
        if isolation:
            risk_factors.append(RiskFactor(factor="Isolation tactics", severity=0.8, evidence="Social isolation indicators"))
        if economic:
            risk_factors.append(RiskFactor(factor="Economic control", severity=0.85, evidence="Financial control patterns"))
        if surveillance:
            risk_factors.append(RiskFactor(factor="Surveillance", severity=0.75, evidence="Monitoring behavior detected"))

        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall_score,
            confidence=0.8, requires_immediate_action=risk_level in ('high', 'critical') or threats,
            risk_factors=risk_factors
        )

        relationship_dynamics = RelationshipDynamics(
            power_dynamics="coercive_control" if overall_score > 0.5 else ("concerning" if overall_score > 0.3 else "unclear"),
            abuse_indicators=[{"type": wheel, "framework": "Duluth Model"} for wheel in duluth_wheels],
            communication_patterns=["coercive" if threats or intimidation else "controlling" if isolation or surveillance else "concerning"] if detected_patterns else []
        )

        findings = Findings(
            detected_patterns=detected_patterns, category_scores=category_scores or {},
            primary_findings=[
                f"Primary concern: {primary_concern or 'None'}",
                f"Power/control intensity: {power_control_intensity:.2f}",
                f"Duluth wheels active: {len(duluth_wheels)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms, model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="coercion_tactics_analyzer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            extensions={
                "power_control_intensity": power_control_intensity,
                "duluth_model_wheels": duluth_wheels,
                "isolation_indicators": isolation,
                "economic_control": economic,
                "surveillance_detected": surveillance,
                "threat_patterns": threats,
                "intimidation_markers": intimidation
            }
        )


class BoundaryViolationAdapter(BaseAdapter):
    """Adapter for BoundaryViolationTracker output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'violations_found'):
            violations = analysis_result.violations_found
            category_scores = analysis_result.category_scores
            overall_score = analysis_result.overall_score
            risk_level = analysis_result.risk_level
            primary_concern = analysis_result.primary_concern
            request_escalation = analysis_result.request_escalation_detected
            consent_violations = analysis_result.consent_violations
            pressure_tactics = analysis_result.pressure_tactics_used
            guilt_tripping = analysis_result.guilt_tripping_detected
            respect_for_no = analysis_result.respect_for_no
            pushback_intensity = analysis_result.boundary_pushback_intensity
        else:
            violations = analysis_result.get('violations_found', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_concern = analysis_result.get('primary_concern')
            request_escalation = analysis_result.get('request_escalation_detected', False)
            consent_violations = analysis_result.get('consent_violations', False)
            pressure_tactics = analysis_result.get('pressure_tactics_used', False)
            guilt_tripping = analysis_result.get('guilt_tripping_detected', False)
            respect_for_no = analysis_result.get('respect_for_no', 1.0)
            pushback_intensity = analysis_result.get('boundary_pushback_intensity', 0.0)

        detected_patterns = []
        for i, v in enumerate(violations):
            sub = getattr(v, 'subcategory', '') if hasattr(v, 'subcategory') else v.get('subcategory', '')
            matched = getattr(v, 'matched_text', '') if hasattr(v, 'matched_text') else v.get('matched_text', '')
            sev = getattr(v, 'severity', 0.5) if hasattr(v, 'severity') else v.get('severity', 0.5)
            conf = getattr(v, 'confidence', 0.7) if hasattr(v, 'confidence') else v.get('confidence', 0.7)
            violation_type = getattr(v, 'violation_type', '') if hasattr(v, 'violation_type') else v.get('violation_type', '')
            desc = getattr(v, 'description', '') if hasattr(v, 'description') else v.get('description', '')
            detected_patterns.append(DetectedPattern(
                pattern_id=f"boundary_{sub}_{violation_type}_{i}", category="boundary_violation", subcategory=sub,
                matched_text=matched, severity=sev, confidence=conf,
                clinical_framework="Consent and Boundary Framework",
                description=desc, requires_immediate_action=sev >= 0.9 or sub == "consent_violation"
            ))

        risk_factors = []
        if consent_violations:
            risk_factors.append(RiskFactor(factor="Consent violations", severity=0.9, evidence="Direct consent boundaries crossed"))
        if respect_for_no < 0.5:
            risk_factors.append(RiskFactor(factor="Low respect for boundaries", severity=0.85, evidence=f"Respect score: {respect_for_no:.2f}"))
        if request_escalation:
            risk_factors.append(RiskFactor(factor="Request escalation", severity=0.7, evidence="Escalating request pattern detected"))
        if pressure_tactics:
            risk_factors.append(RiskFactor(factor="Pressure tactics", severity=0.75, evidence="Pressure tactics used"))
        if guilt_tripping:
            risk_factors.append(RiskFactor(factor="Guilt tripping", severity=0.65, evidence="Guilt manipulation detected"))

        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall_score,
            confidence=0.75, requires_immediate_action=consent_violations or risk_level in ('high', 'critical'),
            risk_factors=risk_factors
        )

        relationship_dynamics = RelationshipDynamics(
            power_dynamics="boundary_violating" if overall_score > 0.5 else ("pressuring" if overall_score > 0.3 else "unclear"),
            reciprocity_score=respect_for_no,
            communication_patterns=[p for p in [
                "consent_violating" if consent_violations else None,
                "escalating_requests" if request_escalation else None,
                "pressure_tactics" if pressure_tactics else None,
                "guilt_manipulation" if guilt_tripping else None
            ] if p]
        )

        findings = Findings(
            detected_patterns=detected_patterns, category_scores=category_scores or {},
            primary_findings=[
                f"Primary concern: {primary_concern or 'None'}",
                f"Respect for boundaries: {respect_for_no:.2f}",
                f"Pushback intensity: {pushback_intensity:.2f}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms, model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="boundary_violation_tracker", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            extensions={
                "respect_for_no": respect_for_no,
                "boundary_pushback_intensity": pushback_intensity,
                "request_escalation_detected": request_escalation,
                "consent_violations": consent_violations,
                "pressure_tactics_used": pressure_tactics,
                "guilt_tripping_detected": guilt_tripping
            }
        )


class SocialNetworkAdapter(BaseAdapter):
    """Adapter for SocialNetworkAnalyzer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            isolation_score = getattr(analysis_result, 'isolation_score', 0.0)
            isolation_risk = getattr(analysis_result, 'isolation_risk', 'low')
            loneliness_risk = getattr(analysis_result, 'loneliness_risk', 'low')
            social_health = getattr(analysis_result, 'social_health', 'unknown')
            network_size = getattr(analysis_result, 'network_size_estimate', 0)
            support_quality = getattr(analysis_result, 'social_support_quality', 'unknown')
            vulnerable = getattr(analysis_result, 'vulnerable_to_manipulation', False)
        else:
            isolation_score = analysis_result.get('isolation_score', 0.0)
            isolation_risk = analysis_result.get('isolation_risk', 'low')
            loneliness_risk = analysis_result.get('loneliness_risk', 'low')
            social_health = analysis_result.get('social_health', 'unknown')
            network_size = analysis_result.get('network_size_estimate', 0)
            support_quality = analysis_result.get('social_support_quality', 'unknown')
            vulnerable = analysis_result.get('vulnerable_to_manipulation', False)

        detected_patterns = []
        if isolation_score > 0.3:
            detected_patterns.append(DetectedPattern(
                pattern_id="isolation_indicator", category="social_network", subcategory="isolation",
                matched_text="Social isolation indicators", severity=isolation_score, confidence=0.75,
                clinical_framework="Social Support Theory", requires_immediate_action=isolation_risk == 'critical'
            ))

        risk_score = isolation_score
        if vulnerable: risk_score = max(risk_score, 0.7)
        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(isolation_risk), overall_score=risk_score, confidence=0.7,
            requires_immediate_action=isolation_risk == 'critical',
            risk_factors=[RiskFactor(factor="Social isolation", severity=isolation_score, evidence=f"Score: {isolation_score:.2f}"),
                         RiskFactor(factor="Manipulation vulnerability", severity=0.8, evidence="Weak support")] if vulnerable else [],
            protective_factors=[ProtectiveFactor(factor="Social support", strength=network_size / 10, evidence=f"{network_size} contacts")] if network_size > 0 else []
        )
        category_scores = {"isolation": isolation_score, "support_quality": {"strong": 0.9, "moderate": 0.6, "weak": 0.3}.get(support_quality, 0.5)}
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Social health: {social_health}", f"Network size: {network_size}", f"Isolation risk: {isolation_risk}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="social_network_analyzer", processing_metadata=processing_metadata, findings=findings,
            risk_assessment=risk_assessment, extensions={"network_size": network_size, "social_health": social_health, "vulnerable_to_manipulation": vulnerable}
        )


class DigitalFootprintAdapter(BaseAdapter):
    """Adapter for DigitalFootprintAnalyzer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            risk_score = getattr(analysis_result, 'risk_score', 0.0)
            risk_level = getattr(analysis_result, 'risk_level', 'low')
            privacy_seeking = getattr(analysis_result, 'privacy_seeking_indicators', False)
            evidence_hiding = getattr(analysis_result, 'evidence_hiding_indicators', False)
            conversation_intensity = getattr(analysis_result, 'conversation_intensity', 0.0)
            pattern_anomalies = getattr(analysis_result, 'pattern_anomalies', [])
        else:
            risk_score = analysis_result.get('risk_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            privacy_seeking = analysis_result.get('privacy_seeking_indicators', False)
            evidence_hiding = analysis_result.get('evidence_hiding_indicators', False)
            conversation_intensity = analysis_result.get('conversation_intensity', 0.0)
            pattern_anomalies = analysis_result.get('pattern_anomalies', [])

        detected_patterns = []
        if privacy_seeking:
            detected_patterns.append(DetectedPattern(pattern_id="privacy_seeking", category="digital_footprint",
                                                      subcategory="privacy", matched_text="Privacy-seeking behavior", severity=0.5, confidence=0.75))
        if evidence_hiding:
            detected_patterns.append(DetectedPattern(pattern_id="evidence_hiding", category="digital_footprint",
                                                      subcategory="concealment", matched_text="Evidence hiding indicators",
                                                      severity=0.8, confidence=0.8, requires_immediate_action=True))
        for i, anomaly in enumerate(pattern_anomalies):
            detected_patterns.append(DetectedPattern(pattern_id=f"anomaly_{i}", category="digital_footprint",
                                                      subcategory="anomaly", matched_text=anomaly, severity=0.6, confidence=0.65))

        category_scores = {"privacy_seeking": 0.7 if privacy_seeking else 0.0, "evidence_hiding": 0.9 if evidence_hiding else 0.0,
                          "conversation_intensity": conversation_intensity}
        risk_assessment = RiskAssessment(risk_level=normalize_risk_level(risk_level), overall_score=risk_score,
                                          confidence=0.7, requires_immediate_action=evidence_hiding and risk_level in ['high', 'critical'])
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Risk level: {risk_level}", f"Privacy seeking: {privacy_seeking}", f"Evidence hiding: {evidence_hiding}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns), messages_analyzed=len(messages) if messages else 0)
        return UnifiedNLPOutput(
            analyzer_type="digital_footprint_analyzer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, extensions={"pattern_anomalies": pattern_anomalies}
        )


class SubstanceReferenceAdapter(BaseAdapter):
    """Adapter for SubstanceReferenceDetector output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, '__dict__'):
            patterns_found = getattr(analysis_result, 'patterns_found', [])
            category_scores = getattr(analysis_result, 'category_scores', {})
            overall_score = getattr(analysis_result, 'overall_score', 0.0)
            risk_level = getattr(analysis_result, 'risk_level', 'low')
            primary_concern = getattr(analysis_result, 'primary_concern', None)
            substances = getattr(analysis_result, 'substances_mentioned', [])
            active_use = getattr(analysis_result, 'active_use_indicators', False)
            seeking = getattr(analysis_result, 'seeking_behavior', False)
            recovery = getattr(analysis_result, 'recovery_indicators', False)
            relapse = getattr(analysis_result, 'relapse_risk', False)
        else:
            patterns_found = analysis_result.get('patterns_found', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_concern = analysis_result.get('primary_concern')
            substances = analysis_result.get('substances_mentioned', [])
            active_use = analysis_result.get('active_use_indicators', False)
            seeking = analysis_result.get('seeking_behavior', False)
            recovery = analysis_result.get('recovery_indicators', False)
            relapse = analysis_result.get('relapse_risk', False)

        detected_patterns = []
        for pat in patterns_found:
            sub = getattr(pat, 'subcategory', 'unknown') if hasattr(pat, '__dict__') else pat.get('subcategory', 'unknown')
            matched = getattr(pat, 'matched_text', '') if hasattr(pat, '__dict__') else pat.get('matched_text', '')
            sev = getattr(pat, 'severity', 0.5) if hasattr(pat, '__dict__') else pat.get('severity', 0.5)
            conf = getattr(pat, 'confidence', 0.7) if hasattr(pat, '__dict__') else pat.get('confidence', 0.7)
            pos = getattr(pat, 'start_pos', 0) if hasattr(pat, '__dict__') else pat.get('start_pos', 0)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"substance_{sub}_{pos}", category="substance_reference", subcategory=sub,
                matched_text=matched, severity=sev, confidence=conf, position={"start": pos},
                clinical_framework="DSM-5 Substance Use Disorder", requires_immediate_action=seeking or relapse
            ))

        risk_factors = []
        if active_use: risk_factors.append(RiskFactor(factor="Active substance use", severity=0.8, evidence="Use indicators detected"))
        if seeking: risk_factors.append(RiskFactor(factor="Substance seeking behavior", severity=0.9, evidence="Seeking patterns found"))
        if relapse: risk_factors.append(RiskFactor(factor="Relapse risk", severity=0.85, evidence="Relapse indicators present"))
        protective_factors = [ProtectiveFactor(factor="Recovery engagement", strength=0.7, evidence="Recovery language detected")] if recovery else []

        risk_assessment = RiskAssessment(risk_level=normalize_risk_level(risk_level), overall_score=overall_score,
                                          confidence=0.8, requires_immediate_action=seeking or (relapse and active_use),
                                          risk_factors=risk_factors, protective_factors=protective_factors)
        recommendations = None
        if overall_score > 0.3:
            recommendations = Recommendations(
                immediate_actions=["Monitor for substance acquisition attempts"] if seeking else [],
                therapeutic_interventions=[TherapeuticIntervention(intervention="Motivational Interviewing",
                                                                    modality="Substance Use Counseling", target="Substance use patterns")],
                crisis_resources=DEFAULT_CRISIS_RESOURCES if overall_score > 0.6 else []
            )
        findings = Findings(detected_patterns=detected_patterns, category_scores=category_scores,
                           primary_findings=[f"Risk level: {risk_level}", f"Primary concern: {primary_concern or 'None'}",
                                             f"Substances: {', '.join(substances) if substances else 'None'}"],
                           total_pattern_count=len(detected_patterns))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="substance_reference_detector", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, recommendations=recommendations,
            extensions={"substances_mentioned": substances, "active_use": active_use, "seeking_behavior": seeking,
                       "recovery_indicators": recovery, "relapse_risk": relapse}
        )


# =============================================================================
# CORE ANALYZER ADAPTERS
# =============================================================================

class ManipulationDetectorAdapter(BaseAdapter):
    """Adapter for ManipulationDetector output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'patterns_found'):
            patterns = analysis_result.patterns_found
            category_scores = analysis_result.category_scores
            overall_score = analysis_result.overall_score
            risk_level = analysis_result.risk_level
            primary_tactic = analysis_result.primary_tactic
            emotional_harm = analysis_result.emotional_harm_score
            coercion = analysis_result.coercion_score
            reality_distortion = analysis_result.reality_distortion_score
        else:
            patterns = analysis_result.get('patterns_found', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_tactic = analysis_result.get('primary_tactic')
            emotional_harm = analysis_result.get('emotional_harm_score', 0.0)
            coercion = analysis_result.get('coercion_score', 0.0)
            reality_distortion = analysis_result.get('reality_distortion_score', 0.0)

        detected_patterns = []
        for i, p in enumerate(patterns):
            sub = getattr(p, 'subcategory', '') if hasattr(p, 'subcategory') else p.get('subcategory', '')
            matched = getattr(p, 'matched_text', '') if hasattr(p, 'matched_text') else p.get('matched_text', '')
            sev = getattr(p, 'severity', 0.5) if hasattr(p, 'severity') else p.get('severity', 0.5)
            conf = getattr(p, 'confidence', 0.7) if hasattr(p, 'confidence') else p.get('confidence', 0.7)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"manipulation_{sub}_{i}", category="manipulation", subcategory=sub,
                matched_text=matched, severity=sev, confidence=conf,
                clinical_framework="Coercive Control Framework",
                requires_immediate_action=sev >= 0.85 or sub == "threats"
            ))

        risk_factors = []
        if emotional_harm > 0.5:
            risk_factors.append(RiskFactor(factor="Emotional harm", severity=emotional_harm, evidence="Manipulation patterns detected"))
        if coercion > 0.5:
            risk_factors.append(RiskFactor(factor="Coercive behavior", severity=coercion, evidence="Threats or guilt manipulation"))
        if reality_distortion > 0.5:
            risk_factors.append(RiskFactor(factor="Reality distortion", severity=reality_distortion, evidence="Gaslighting detected"))

        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall_score,
            confidence=0.75, requires_immediate_action=coercion > 0.7 or "threats" in (category_scores or {}),
            risk_factors=risk_factors
        )
        relationship_dynamics = RelationshipDynamics(
            power_dynamics="imbalanced" if overall_score > 0.4 else "unclear",
            abuse_indicators=[{"type": t, "severity": s} for t, s in (category_scores or {}).items() if s > 0.3]
        )
        findings = Findings(
            detected_patterns=detected_patterns, category_scores=category_scores or {},
            primary_findings=[f"Primary tactic: {primary_tactic or 'None'}", f"Emotional harm: {emotional_harm:.2f}",
                             f"Coercion: {coercion:.2f}", f"Reality distortion: {reality_distortion:.2f}"],
            total_pattern_count=len(detected_patterns)
        )
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="manipulation_detector", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            extensions={"emotional_harm_score": emotional_harm, "coercion_score": coercion,
                       "reality_distortion_score": reality_distortion}
        )


class DeceptionAnalyzerAdapter(BaseAdapter):
    """Adapter for DeceptionAnalyzer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'markers'):
            markers = analysis_result.markers
            category_scores = analysis_result.category_scores
            overall_score = analysis_result.overall_deception_score
            cognitive_load = analysis_result.cognitive_load_indicator
            consistency = analysis_result.statement_consistency_score
            credibility = analysis_result.credibility_assessment
            linguistic_indicators = analysis_result.linguistic_indicators
        else:
            markers = analysis_result.get('markers', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_deception_score', 0.0)
            cognitive_load = analysis_result.get('cognitive_load_indicator', 0.0)
            consistency = analysis_result.get('statement_consistency_score', 1.0)
            credibility = analysis_result.get('credibility_assessment', 'credible')
            linguistic_indicators = analysis_result.get('linguistic_indicators', {})

        detected_patterns = []
        for i, m in enumerate(markers):
            cat = getattr(m, 'category', '') if hasattr(m, 'category') else m.get('category', '')
            matched = getattr(m, 'matched_text', '') if hasattr(m, 'matched_text') else m.get('matched_text', '')
            conf = getattr(m, 'confidence', 0.6) if hasattr(m, 'confidence') else m.get('confidence', 0.6)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"deception_{cat}_{i}", category="deception", subcategory=cat,
                matched_text=matched, severity=conf * 0.8, confidence=conf,
                clinical_framework="Forensic Linguistics"
            ))

        risk_level = "high" if credibility == "deceptive" else ("moderate" if credibility == "questionable" else "low")
        risk_assessment = RiskAssessment(
            risk_level=risk_level, overall_score=overall_score,
            confidence=sum(d.confidence for d in detected_patterns) / max(len(detected_patterns), 1)
        )
        linguistic_analysis = LinguisticAnalysis(
            coherence_score=consistency,
            linguistic_complexity={"cognitive_load": cognitive_load, "lexical_diversity": linguistic_indicators.get('lexical_diversity', 0.5)}
        )
        findings = Findings(
            detected_patterns=detected_patterns, category_scores=category_scores or {},
            primary_findings=[f"Credibility: {credibility}", f"Consistency: {consistency:.2f}", f"Cognitive load: {cognitive_load:.2f}"],
            total_pattern_count=len(detected_patterns)
        )
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="deception_analyzer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, linguistic_analysis=linguistic_analysis,
            extensions={"credibility_assessment": credibility, "cognitive_load_indicator": cognitive_load}
        )


class GroomingDetectorAdapter(BaseAdapter):
    """Adapter for GroomingDetector output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'patterns_found'):
            patterns = analysis_result.patterns_found
            category_scores = analysis_result.category_scores
            overall_score = analysis_result.overall_score
            risk_level = analysis_result.risk_level
            primary_concern = analysis_result.primary_concern
            timeline_progression = analysis_result.timeline_progression
        else:
            patterns = analysis_result.get('patterns_found', [])
            category_scores = analysis_result.get('category_scores', {})
            overall_score = analysis_result.get('overall_score', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_concern = analysis_result.get('primary_concern')
            timeline_progression = analysis_result.get('timeline_progression', [])

        detected_patterns = []
        for i, p in enumerate(patterns):
            sub = getattr(p, 'subcategory', '') if hasattr(p, 'subcategory') else p.get('subcategory', '')
            matched = getattr(p, 'matched_text', '') if hasattr(p, 'matched_text') else p.get('matched_text', '')
            sev = getattr(p, 'severity', 0.5) if hasattr(p, 'severity') else p.get('severity', 0.5)
            conf = getattr(p, 'confidence', 0.7) if hasattr(p, 'confidence') else p.get('confidence', 0.7)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"grooming_{sub}_{i}", category="grooming", subcategory=sub,
                matched_text=matched, severity=sev, confidence=conf,
                clinical_framework="Grooming Stage Model",
                requires_immediate_action=sev >= 0.8 or sub in ['control', 'desensitization']
            ))

        stage_count = len(timeline_progression) if timeline_progression else 0
        risk_factors = [RiskFactor(factor=f"Stage: {s}", severity=category_scores.get(s, 0.5), evidence=f"{s} detected")
                       for s in (timeline_progression or []) if category_scores.get(s, 0) > 0.3]
        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall_score,
            confidence=0.75, requires_immediate_action=risk_level in ['high', 'critical'],
            risk_factors=risk_factors, risk_trajectory="escalating" if stage_count >= 3 else "stable"
        )
        relationship_dynamics = RelationshipDynamics(
            power_dynamics="exploitative" if overall_score > 0.5 else "unclear",
            boundary_health="violated" if overall_score > 0.4 else "unclear"
        )
        recommendations = Recommendations(
            immediate_actions=["Report to appropriate authorities", "Document interactions"] if risk_level in ['high', 'critical'] else [],
            crisis_resources=DEFAULT_CRISIS_RESOURCES if risk_level in ['high', 'critical'] else []
        )
        findings = Findings(
            detected_patterns=detected_patterns, category_scores=category_scores or {},
            primary_findings=[f"Primary concern: {primary_concern or 'None'}",
                             f"Stages detected: {', '.join(timeline_progression or ['None'])}"],
            total_pattern_count=len(detected_patterns)
        )
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns))
        return UnifiedNLPOutput(
            analyzer_type="grooming_detector", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, relationship_dynamics=relationship_dynamics,
            recommendations=recommendations, extensions={"timeline_progression": timeline_progression or []}
        )


class IntentClassifierAdapter(BaseAdapter):
    """Adapter for IntentClassifier output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'primary_intent'):
            primary_intent = analysis_result.primary_intent
            intent_scores = analysis_result.intent_scores
            confidence = analysis_result.confidence
            communication_style = analysis_result.communication_style
            action_orientation = analysis_result.action_orientation
            emotional_tone = analysis_result.emotional_tone
        else:
            primary_intent = analysis_result.get('primary_intent', 'neutral')
            intent_scores = analysis_result.get('intent_scores', {})
            confidence = analysis_result.get('confidence', 0.5)
            communication_style = analysis_result.get('communication_style', 'neutral')
            action_orientation = analysis_result.get('action_orientation', 'none')
            emotional_tone = analysis_result.get('emotional_tone', 'neutral')

        detected_patterns = [DetectedPattern(
            pattern_id=f"intent_{primary_intent}", category="intent", subcategory=primary_intent,
            matched_text=primary_intent, severity=intent_scores.get(primary_intent, 0.5),
            confidence=confidence, description=f"{primary_intent} intent detected"
        )]

        risk_score = 0.6 if primary_intent in ['coercive', 'controlling'] else (0.3 if primary_intent == 'conflictive' else 0.1)
        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(risk_score), overall_score=risk_score, confidence=confidence
        )
        tone_map = {'warm': 0.6, 'caring': 0.5, 'neutral': 0.0, 'cold': -0.3, 'hostile': -0.7}
        linguistic_analysis = LinguisticAnalysis(
            emotional_valence=tone_map.get(emotional_tone, 0.0),
            sentiment_label="positive" if emotional_tone in ['warm', 'caring'] else ("negative" if emotional_tone in ['cold', 'hostile'] else "neutral"),
            dominant_emotions=[emotional_tone] if emotional_tone != 'neutral' else []
        )
        findings = Findings(
            detected_patterns=detected_patterns, category_scores=intent_scores or {},
            primary_findings=[f"Intent: {primary_intent}", f"Style: {communication_style}", f"Tone: {emotional_tone}"],
            total_pattern_count=len(detected_patterns)
        )
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=1)
        return UnifiedNLPOutput(
            analyzer_type="intent_classifier", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, linguistic_analysis=linguistic_analysis,
            extensions={"primary_intent": primary_intent, "communication_style": communication_style,
                       "action_orientation": action_orientation, "emotional_tone": emotional_tone}
        )


class RiskScorerAdapter(BaseAdapter):
    """Adapter for BehavioralRiskScorer output."""

    @classmethod
    def to_unified(
        cls, analysis_result: Any,
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        if hasattr(analysis_result, 'grooming_risk'):
            grooming = analysis_result.grooming_risk
            manipulation = analysis_result.manipulation_risk
            deception = analysis_result.deception_risk
            hostility = analysis_result.hostility_risk
            # NEW: Additional risk dimensions
            coercion = getattr(analysis_result, 'coercion_risk', 0.0)
            love_bombing = getattr(analysis_result, 'love_bombing_risk', 0.0)
            boundary_violation = getattr(analysis_result, 'boundary_violation_risk', 0.0)
            overall = analysis_result.overall_risk
            risk_level = analysis_result.risk_level
            primary_concern = analysis_result.primary_concern
            escalation = analysis_result.escalation_risk
            immediate_danger = analysis_result.immediate_danger
            recs = analysis_result.recommendations
            intervention_priority = analysis_result.intervention_priority
        else:
            grooming = analysis_result.get('grooming_risk', 0.0)
            manipulation = analysis_result.get('manipulation_risk', 0.0)
            deception = analysis_result.get('deception_risk', 0.0)
            hostility = analysis_result.get('hostility_risk', 0.0)
            # NEW: Additional risk dimensions
            coercion = analysis_result.get('coercion_risk', 0.0)
            love_bombing = analysis_result.get('love_bombing_risk', 0.0)
            boundary_violation = analysis_result.get('boundary_violation_risk', 0.0)
            overall = analysis_result.get('overall_risk', 0.0)
            risk_level = analysis_result.get('risk_level', 'low')
            primary_concern = analysis_result.get('primary_concern')
            escalation = analysis_result.get('escalation_risk', 0.0)
            immediate_danger = analysis_result.get('immediate_danger', False)
            recs = analysis_result.get('recommendations', [])
            intervention_priority = analysis_result.get('intervention_priority', 'routine')

        risk_factors = []
        if grooming > 0.3: risk_factors.append(RiskFactor(factor="Grooming", severity=grooming, evidence="Pattern detected"))
        if manipulation > 0.3: risk_factors.append(RiskFactor(factor="Manipulation", severity=manipulation, evidence="Pattern detected"))
        if deception > 0.3: risk_factors.append(RiskFactor(factor="Deception", severity=deception, evidence="Pattern detected"))
        if hostility > 0.3: risk_factors.append(RiskFactor(factor="Hostility", severity=hostility, evidence="Pattern detected"))
        # NEW: Additional risk factors
        if coercion > 0.3: risk_factors.append(RiskFactor(factor="Coercion", severity=coercion, evidence="Pattern detected"))
        if love_bombing > 0.3: risk_factors.append(RiskFactor(factor="Love Bombing", severity=love_bombing, evidence="Pattern detected"))
        if boundary_violation > 0.3: risk_factors.append(RiskFactor(factor="Boundary Violation", severity=boundary_violation, evidence="Pattern detected"))

        urgency_map = {'emergency': 'immediate', 'urgent': 'hours', 'priority': 'days', 'routine': 'weeks'}
        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(risk_level), overall_score=overall, confidence=0.8,
            requires_immediate_action=immediate_danger or intervention_priority == 'emergency',
            estimated_urgency=urgency_map.get(intervention_priority, 'unknown'),
            risk_factors=risk_factors, risk_trajectory="escalating" if escalation > 0.5 else "stable"
        )
        recommendations = Recommendations(
            immediate_actions=[r for r in (recs or []) if 'CRITICAL' in r or 'URGENT' in r or 'EMERGENCY' in r],
            safety_planning=[r for r in (recs or []) if 'CRITICAL' not in r and 'URGENT' not in r and 'EMERGENCY' not in r],
            crisis_resources=DEFAULT_CRISIS_RESOURCES if immediate_danger else []
        )
        # ENHANCED: Include all 7 risk dimensions in category scores
        category_scores = {
            "grooming": grooming, "manipulation": manipulation, "deception": deception, "hostility": hostility,
            "coercion": coercion, "love_bombing": love_bombing, "boundary_violation": boundary_violation
        }
        findings = Findings(
            detected_patterns=[], category_scores=category_scores,
            primary_findings=[f"Primary concern: {primary_concern or 'None'}", f"Intervention: {intervention_priority}",
                             f"Escalation risk: {escalation:.2f}"],
            total_pattern_count=0
        )
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0")
        return UnifiedNLPOutput(
            analyzer_type="risk_scorer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, recommendations=recommendations,
            extensions={
                "grooming_risk": grooming, "manipulation_risk": manipulation, "deception_risk": deception,
                "hostility_risk": hostility, "coercion_risk": coercion, "love_bombing_risk": love_bombing,
                "boundary_violation_risk": boundary_violation, "escalation_risk": escalation, "immediate_danger": immediate_danger
            }
        )


# =============================================================================
# UTILITY/SUPPORT ANALYZER ADAPTERS
# =============================================================================

class PersonAnalyzerAdapter(BaseAdapter):
    """
    Adapter for PersonAnalyzer output.

    Maps person identification, interaction patterns, gaslighting detection,
    and relationship dynamics to unified output format.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert PersonAnalyzer output to UnifiedNLPOutput."""
        # Extract sub-results
        person_identification = analysis_result.get('person_identification', {})
        interaction_patterns = analysis_result.get('interaction_patterns', {})
        gaslighting_detection = analysis_result.get('gaslighting_detection', {})
        relationship_analysis = analysis_result.get('relationship_analysis', {})
        intervention = analysis_result.get('intervention_recommendations', {})

        # Build detected patterns from gaslighting indicators
        detected_patterns = []
        gaslighting_indicators = gaslighting_detection.get('gaslighting_indicators', {})

        severity_map = {'reality_denial': 0.9, 'blame_shifting': 0.8, 'trivializing': 0.7,
                       'diverting': 0.6, 'countering': 0.7}

        for category, indicators in gaslighting_indicators.items():
            for ind in indicators:
                severity = severity_map.get(category, 0.5)
                detected_patterns.append(DetectedPattern(
                    pattern_id=f"gaslighting_{category}_{ind.get('message_index', 0)}",
                    category="gaslighting", subcategory=category,
                    matched_text=ind.get('phrase', ''),
                    context_text=ind.get('context', '')[:200],
                    severity=severity, confidence=0.75,
                    message_index=ind.get('message_index', 0),
                    speaker=ind.get('speaker', 'Unknown'),
                    clinical_framework="DARVO/Gaslighting Framework"
                ))

        # Build relationship dynamics
        power_dynamics = relationship_analysis.get('power_dynamics', {})
        control_patterns = relationship_analysis.get('control_patterns', {})
        abuse_indicators = [{'type': ct, 'count': len(ci), 'severity': 'high' if len(ci) > 3 else 'moderate'}
                          for ct, ci in control_patterns.items() if ci]

        relationship_dynamics = RelationshipDynamics(
            power_dynamics=power_dynamics.get('severity', 'unknown'),
            communication_patterns=list(interaction_patterns.get('pattern_analysis', {}).keys()),
            boundary_health='unhealthy' if power_dynamics.get('power_imbalance') else 'unclear',
            abuse_indicators=abuse_indicators
        )

        # Build speaker profiles
        speaker_profiles = {}
        for person in person_identification.get('persons', []):
            name = person.get('name', 'Unknown')
            role = person.get('role', 'participant')
            risk_level = 'high' if role == 'perpetrator' else ('moderate' if role == 'victim' else 'low')
            speaker_profiles[name] = SpeakerProfile(
                speaker_name=name, message_count=person.get('message_count', 0),
                pattern_count=len([p for p in detected_patterns if p.speaker == name]),
                risk_level=risk_level, primary_concerns=[role] if role in ['perpetrator', 'victim'] else [],
                profile_specific_data={'role': role, 'aliases': person.get('aliases', []),
                                       'communication_style': person.get('characteristics', {}).get('communication_style', 'neutral')}
            )

        # Build risk assessment
        gaslighting_risk = gaslighting_detection.get('gaslighting_risk', 'low')
        power_imbalance = relationship_analysis.get('power_imbalance', False)
        risk_map = {'low': 0.2, 'moderate': 0.5, 'high': 0.75, 'critical': 0.9}
        overall_score = risk_map.get(gaslighting_risk, 0.3) + (0.15 if power_imbalance else 0)

        risk_assessment = RiskAssessment(
            risk_level=normalize_risk_level(gaslighting_risk) if gaslighting_risk != 'low' else ('moderate' if power_imbalance else 'low'),
            overall_score=min(overall_score, 1.0), confidence=0.7,
            risk_factors=[RiskFactor(factor="Gaslighting patterns",
                                     severity=normalize_severity_to_score(gaslighting_risk),
                                     evidence=f"{gaslighting_detection.get('total_indicators', 0)} indicators")]
            if gaslighting_detection.get('total_indicators', 0) > 0 else []
        )

        recommendations = Recommendations(
            immediate_actions=intervention.get('recommendations', [])[:3],
            safety_planning=intervention.get('follow_up_actions', []),
            crisis_resources=DEFAULT_CRISIS_RESOURCES if gaslighting_risk in ['high', 'critical'] else []
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={'gaslighting': normalize_severity_to_score(gaslighting_risk),
                           'power_imbalance': 0.8 if power_imbalance else 0.2},
            primary_findings=intervention.get('summary', {}).get('key_findings', []),
            total_pattern_count=len(detected_patterns)
        )

        input_summary = InputSummary(
            total_messages=len(messages) if messages else 0,
            total_speakers=person_identification.get('total_speakers', 0),
            speaker_names=[p.get('name', '') for p in person_identification.get('persons', [])]
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms, model_version="1.0.0",
            patterns_matched=len(detected_patterns), messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="person_analyzer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, input_summary=input_summary,
            relationship_dynamics=relationship_dynamics, recommendations=recommendations,
            speaker_profiles=speaker_profiles,
            extensions={'person_identification': {'conversation_type': person_identification.get('conversation_type'),
                                                  'primary_dyad': person_identification.get('primary_dyad')},
                       'case_formulation': intervention.get('case_formulation', {})}
        )


class AIContentDetectorAdapter(BaseAdapter):
    """Adapter for AIContentDetector output."""

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert AIContentDetector output to UnifiedNLPOutput."""
        # Handle ConversationAIDetection result
        if 'overall_ai_likelihood' in analysis_result or hasattr(analysis_result, 'overall_ai_likelihood'):
            overall_likelihood = analysis_result.get('overall_ai_likelihood', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'overall_ai_likelihood', 0)
            messages_flagged = analysis_result.get('messages_flagged', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'messages_flagged', 0)
            total_messages = analysis_result.get('total_messages', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'total_messages', 0)
            high_confidence_ai = analysis_result.get('high_confidence_ai', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'high_confidence_ai', [])
            speaker_ai_scores = analysis_result.get('speaker_ai_scores', {}) if isinstance(analysis_result, dict) else getattr(analysis_result, 'speaker_ai_scores', {})
            speakers_flagged = analysis_result.get('speakers_flagged', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'speakers_flagged', [])

            detected_patterns = []
            for det in high_confidence_ai:
                detected_patterns.append(DetectedPattern(
                    pattern_id=f"ai_content_{det.get('message_index', 0)}",
                    category="ai_generated_content", subcategory=det.get('method', 'heuristic'),
                    severity=det.get('confidence', 0.5), confidence=det.get('confidence', 0.5),
                    message_index=det.get('message_index', 0), speaker=det.get('sender', 'Unknown'),
                    clinical_framework="AI Content Detection",
                    supporting_evidence=det.get('indicators', [])
                ))

            speaker_profiles = {speaker: SpeakerProfile(speaker_name=speaker,
                                                        risk_level='moderate' if speaker in speakers_flagged else 'low',
                                                        profile_specific_data={'ai_content_ratio': score})
                               for speaker, score in speaker_ai_scores.items()}

            findings = Findings(
                detected_patterns=detected_patterns,
                category_scores={'ai_generated_content': overall_likelihood, 'human_content': 1.0 - overall_likelihood},
                primary_findings=[f"AI content likelihood: {overall_likelihood:.1%}",
                                 f"Messages flagged: {messages_flagged} of {total_messages}"],
                total_pattern_count=len(detected_patterns)
            )
        else:
            # Single AIDetectionResult
            is_ai = analysis_result.get('is_ai_generated', False) if isinstance(analysis_result, dict) else getattr(analysis_result, 'is_ai_generated', False)
            ai_confidence = analysis_result.get('ai_confidence', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'ai_confidence', 0)
            ai_indicators = analysis_result.get('ai_indicators', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'ai_indicators', [])

            detected_patterns = [DetectedPattern(
                pattern_id="ai_content_single_0", category="ai_generated_content",
                severity=ai_confidence, confidence=ai_confidence,
                supporting_evidence=ai_indicators
            )] if is_ai else []

            speaker_profiles = {}
            findings = Findings(
                detected_patterns=detected_patterns,
                category_scores={'ai_generated_content': ai_confidence},
                primary_findings=[f"AI-generated: {'Yes' if is_ai else 'No'}", f"Confidence: {ai_confidence:.1%}"]
            )

        risk_assessment = RiskAssessment(risk_level='low', overall_score=0.1, confidence=0.7)
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  messages_analyzed=len(messages) if messages else 0)

        return UnifiedNLPOutput(
            analyzer_type="ai_content_detector", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, speaker_profiles=speaker_profiles,
            extensions={'ai_detection_metrics': analysis_result if isinstance(analysis_result, dict) else {}}
        )


class ConfidenceScorerAdapter(BaseAdapter):
    """Adapter for ConfidenceScorer output - provides metadata about confidence calibration."""

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert ConfidenceScorer output to UnifiedNLPOutput."""
        confidence_scores = analysis_result.get('confidence_scores', {})
        speaker_baselines = analysis_result.get('speaker_baselines', {})
        ensemble_confidence = analysis_result.get('ensemble_confidence', {})
        anomalies = analysis_result.get('anomalies', [])

        detected_patterns = [DetectedPattern(
            pattern_id=f"anomaly_{a.get('speaker', 'unknown')}_{a.get('metric', 'unknown')}",
            category="behavioral_anomaly", subcategory=a.get('metric', 'unknown'),
            severity=a.get('deviation', 0.5), confidence=0.7, speaker=a.get('speaker', 'Unknown'),
            description=a.get('description', 'Baseline deviation detected')
        ) for a in anomalies]

        speaker_profiles = {}
        for name, baseline in speaker_baselines.items():
            if isinstance(baseline, dict):
                speaker_profiles[name] = SpeakerProfile(
                    speaker_name=name, message_count=baseline.get('message_count', 0),
                    profile_specific_data={'avg_sentiment': baseline.get('avg_sentiment', 0),
                                          'typical_risk_level': baseline.get('typical_risk_level', 0),
                                          'communication_style': baseline.get('communication_style', 'neutral')}
                )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={'overall_confidence': ensemble_confidence.get('overall_confidence', 0.5),
                           'agreement_score': ensemble_confidence.get('agreement_score', 0.5)},
            primary_findings=[f"Ensemble confidence: {ensemble_confidence.get('overall_confidence', 0):.1%}",
                             f"Anomalies detected: {len(anomalies)}"]
        )

        risk_assessment = RiskAssessment(risk_level='no_risk', overall_score=0.0,
                                          confidence=ensemble_confidence.get('overall_confidence', 0.5))
        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  confidence_calibration="calibrated" if ensemble_confidence else "uncalibrated")

        return UnifiedNLPOutput(
            analyzer_type="confidence_scorer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, speaker_profiles=speaker_profiles,
            extensions={'method_confidences': ensemble_confidence.get('method_confidence', {}),
                       'confidence_factors': ensemble_confidence.get('factors', [])}
        )


class TemporalAnalyzerAdapter(BaseAdapter):
    """Adapter for TemporalAnalyzer output - maps temporal patterns and escalation events."""

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert TemporalAnalyzer output to UnifiedNLPOutput."""
        is_escalating = analysis_result.get('is_escalating', False) if isinstance(analysis_result, dict) else getattr(analysis_result, 'is_escalating', False)
        escalation_score = analysis_result.get('escalation_score', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'escalation_score', 0)
        trend_direction = analysis_result.get('trend_direction', 'stable') if isinstance(analysis_result, dict) else getattr(analysis_result, 'trend_direction', 'stable')
        escalation_events = analysis_result.get('escalation_events', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'escalation_events', [])
        warnings = analysis_result.get('warnings', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'warnings', [])
        insights = analysis_result.get('insights', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'insights', [])
        stage_progression = analysis_result.get('stage_progression', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'stage_progression', [])

        severity_map = {'mild': 0.4, 'moderate': 0.6, 'severe': 0.85}
        detected_patterns = []
        for event in escalation_events:
            evt_type = getattr(event, 'escalation_type', 'unknown') if hasattr(event, 'escalation_type') else event.get('escalation_type', 'unknown')
            msg_idx = getattr(event, 'message_index', 0) if hasattr(event, 'message_index') else event.get('message_index', 0)
            sev = getattr(event, 'severity', 'moderate') if hasattr(event, 'severity') else event.get('severity', 'moderate')
            desc = getattr(event, 'description', '') if hasattr(event, 'description') else event.get('description', '')
            detected_patterns.append(DetectedPattern(
                pattern_id=f"escalation_{evt_type}_{msg_idx}",
                category="temporal_escalation", subcategory=evt_type,
                severity=severity_map.get(sev, 0.5), confidence=0.75,
                message_index=msg_idx, description=desc, clinical_framework="Temporal Risk Analysis"
            ))

        conversation_analysis = ConversationAnalysis(
            overall_risk=cls.score_to_risk_level(escalation_score), risk_trajectory=trend_direction,
            progression_events=stage_progression,
            escalation_points=[{'index': getattr(e, 'message_index', 0) if hasattr(e, 'message_index') else e.get('message_index', 0),
                               'severity': getattr(e, 'severity', 'moderate') if hasattr(e, 'severity') else e.get('severity', 'moderate')}
                              for e in escalation_events]
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={'escalation': escalation_score},
            primary_findings=warnings + insights, total_pattern_count=len(detected_patterns)
        )

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(escalation_score) if is_escalating else 'low',
            overall_score=escalation_score, confidence=0.7, risk_trajectory=trend_direction,
            estimated_urgency='days' if escalation_score > 0.5 else 'weeks'
        )

        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns),
                                                  messages_analyzed=len(messages) if messages else 0)

        return UnifiedNLPOutput(
            analyzer_type="temporal_analyzer", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, conversation_analysis=conversation_analysis,
            extensions={'trend_slope': analysis_result.get('trend_slope', 0) if isinstance(analysis_result, dict) else getattr(analysis_result, 'trend_slope', 0),
                       'frequency_increasing': analysis_result.get('frequency_increasing', False) if isinstance(analysis_result, dict) else getattr(analysis_result, 'frequency_increasing', False),
                       'is_progressing_through_stages': analysis_result.get('is_progressing_through_stages', False) if isinstance(analysis_result, dict) else getattr(analysis_result, 'is_progressing_through_stages', False)}
        )


class PsychologyAgentAdapter(BaseAdapter):
    """Adapter for PsychologyAgent (Clinical/Forensic) output."""

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert PsychologyAgentResult to UnifiedNLPOutput."""
        agent_name = analysis_result.get('agent_name', 'PsychologyNLP') if isinstance(analysis_result, dict) else getattr(analysis_result, 'agent_name', 'PsychologyNLP')
        high_risk_messages = analysis_result.get('high_risk_messages', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'high_risk_messages', [])
        speaker_profiles_raw = analysis_result.get('speaker_profiles', {}) if isinstance(analysis_result, dict) else getattr(analysis_result, 'speaker_profiles', {})
        confidence_notes = analysis_result.get('confidence_notes', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'confidence_notes', [])
        anomalies = analysis_result.get('anomalies', []) if isinstance(analysis_result, dict) else getattr(analysis_result, 'anomalies', [])

        detected_patterns = []
        for msg in high_risk_messages:
            risk_type = msg.get('type', 'unknown')
            detected_patterns.append(DetectedPattern(
                pattern_id=f"psych_{risk_type}_{msg.get('index', 0)}",
                category="psychology_agent_detection", subcategory=risk_type,
                severity=normalize_severity_to_score(msg.get('risk_level', 'moderate')),
                confidence=0.75, message_index=msg.get('index', 0),
                description=f"{agent_name}: {risk_type} detected", clinical_framework=f"{agent_name} Analysis"
            ))

        for anomaly in anomalies:
            detected_patterns.append(DetectedPattern(
                pattern_id=f"anomaly_{anomaly.get('type', 'unknown')}",
                category="behavioral_anomaly", subcategory=anomaly.get('type', 'unknown'),
                severity=0.6, confidence=0.65, clinical_framework=f"{agent_name} Anomaly Detection"
            ))

        # Build speaker profiles from sub-profiles
        speaker_profiles = {}
        all_speakers = set()
        for profile_type, profiles in speaker_profiles_raw.items():
            if isinstance(profiles, dict):
                all_speakers.update(profiles.keys())
        for speaker in all_speakers:
            speaker_profiles[speaker] = SpeakerProfile(
                speaker_name=speaker, pattern_count=len([p for p in detected_patterns if p.speaker == speaker]),
                profile_specific_data={pt: speaker_profiles_raw.get(pt, {}).get(speaker, {})
                                       for pt in ['deception', 'manipulation', 'grooming', 'intent']}
            )

        high_risk_count = len([m for m in high_risk_messages if m.get('risk_level') in ('high', 'critical')])
        overall_score = min(high_risk_count / 5, 1.0) if high_risk_messages else 0.0

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score), overall_score=overall_score, confidence=0.7,
            risk_factors=[RiskFactor(factor=m.get('type', 'unknown'),
                                     severity=normalize_severity_to_score(m.get('risk_level', 'moderate')),
                                     evidence=f"Message index: {m.get('index', 'unknown')}")
                         for m in high_risk_messages[:5]]
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores={'deception': len(speaker_profiles_raw.get('deception', {})) / max(len(all_speakers), 1),
                           'manipulation': len(speaker_profiles_raw.get('manipulation', {})) / max(len(all_speakers), 1)},
            primary_findings=confidence_notes, total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(processing_time_ms=processing_time_ms, model_version="1.0.0",
                                                  patterns_matched=len(detected_patterns),
                                                  messages_analyzed=len(messages) if messages else 0)

        return UnifiedNLPOutput(
            analyzer_type=f"psychology_agent_{agent_name.lower()}", processing_metadata=processing_metadata,
            findings=findings, risk_assessment=risk_assessment, speaker_profiles=speaker_profiles,
            extensions={'agent_name': agent_name, 'high_risk_message_count': len(high_risk_messages),
                       'anomaly_count': len(anomalies)}
        )


class LongitudinalTrackerAdapter(BaseAdapter):
    """
    Adapter for LongitudinalTracker output.

    Maps longitudinal analysis results including trend analysis,
    escalation alerts, and therapeutic progress indicators to unified format.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert LongitudinalTracker output to UnifiedNLPOutput."""
        # Extract trend analyses
        trends = analysis_result.get('trend_analyses', [])
        escalation_alerts = analysis_result.get('escalation_alerts', [])
        progress_indicator = analysis_result.get('progress_indicator', 'insufficient_data')
        risk_trajectory = analysis_result.get('risk_trajectory', 'unknown')
        session_count = analysis_result.get('session_count', 0)

        # Build detected patterns from escalation alerts
        detected_patterns = []
        for alert in escalation_alerts:
            alert_type = alert.get('alert_type', 'unknown') if isinstance(alert, dict) else getattr(alert, 'alert_type', 'unknown')
            severity = alert.get('severity', 0.5) if isinstance(alert, dict) else getattr(alert, 'severity', 0.5)
            detected_patterns.append(DetectedPattern(
                pattern_id=f"longitudinal_alert_{alert_type}",
                category="longitudinal_tracking",
                subcategory=alert_type,
                matched_text="",
                severity=severity,
                confidence=0.75,
                clinical_framework="Temporal Progression Analysis",
                requires_immediate_action=severity > 0.7,
                description=f"Longitudinal alert: {alert_type}"
            ))

        # Calculate risk from trends
        max_risk = 0.0
        category_scores = {}
        for trend in trends:
            metric = trend.get('metric_name', 'unknown') if isinstance(trend, dict) else getattr(trend, 'metric_name', 'unknown')
            direction = trend.get('direction', 'stable') if isinstance(trend, dict) else getattr(trend, 'direction', 'stable')
            if hasattr(direction, 'value'):
                direction = direction.value
            change = abs(trend.get('change_percent', 0) if isinstance(trend, dict) else getattr(trend, 'change_percent', 0))

            # Track risk metrics
            if 'risk' in metric.lower() and direction == 'increasing':
                max_risk = max(max_risk, min(change / 100, 1.0))
            category_scores[metric] = change / 100

        overall_score = max_risk
        if progress_indicator == 'declining':
            overall_score = max(overall_score, 0.5)
        elif progress_indicator == 'improving':
            overall_score = max(0.1, overall_score * 0.5)

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score),
            overall_score=overall_score,
            confidence=0.7 if session_count >= 3 else 0.4,
            risk_trajectory=risk_trajectory,
            requires_immediate_action=any(
                (alert.get('severity', 0) if isinstance(alert, dict) else getattr(alert, 'severity', 0)) > 0.7
                for alert in escalation_alerts
            )
        )

        # Build conversation analysis with progression
        conversation_analysis = ConversationAnalysis(
            risk_trajectory=risk_trajectory,
            progression_events=[
                {
                    'metric': t.get('metric_name', 'unknown') if isinstance(t, dict) else getattr(t, 'metric_name', 'unknown'),
                    'direction': (t.get('direction', 'stable') if isinstance(t, dict) else getattr(t, 'direction', 'stable')).value if hasattr(t.get('direction', 'stable') if isinstance(t, dict) else getattr(t, 'direction', 'stable'), 'value') else str(t.get('direction', 'stable') if isinstance(t, dict) else getattr(t, 'direction', 'stable')),
                    'change_percent': t.get('change_percent', 0) if isinstance(t, dict) else getattr(t, 'change_percent', 0)
                }
                for t in trends[:10]
            ]
        )

        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=category_scores,
            primary_findings=[
                f"Progress indicator: {progress_indicator}",
                f"Risk trajectory: {risk_trajectory}",
                f"Sessions analyzed: {session_count}",
                f"Escalation alerts: {len(escalation_alerts)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns)
        )

        return UnifiedNLPOutput(
            analyzer_type="longitudinal_tracker",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            conversation_analysis=conversation_analysis,
            extensions={
                'session_count': session_count,
                'progress_indicator': progress_indicator,
                'trend_count': len(trends),
                'trends_summary': [{
                    'metric': t.get('metric_name', 'unknown') if isinstance(t, dict) else getattr(t, 'metric_name', 'unknown'),
                    'direction': str(t.get('direction', 'stable') if isinstance(t, dict) else getattr(t, 'direction', 'stable'))
                } for t in trends[:5]]
            }
        )


# =============================================================================
# ADAPTER REGISTRY
# =============================================================================

ADAPTER_REGISTRY = {
    "cognitive_distortion_detector": CognitiveDistortionAdapter,
    "trauma_language_detector": TraumaLanguageAdapter,
    "self_harm_indicator_detector": SelfHarmIndicatorAdapter,
    "sentiment_analyzer": SentimentAnalyzerAdapter,
    "attachment_style_analyzer": AttachmentStyleAdapter,
    # Core analyzers
    "manipulation_detector": ManipulationDetectorAdapter,
    "deception_analyzer": DeceptionAnalyzerAdapter,
    "grooming_detector": GroomingDetectorAdapter,
    "intent_classifier": IntentClassifierAdapter,
    "risk_scorer": RiskScorerAdapter,
    # Linguistic analyzers
    "linguistic_complexity_analyzer": LinguisticComplexityAdapter,
    "linguistic_mirroring_detector": LinguisticMirroringAdapter,
    "politeness_analyzer": PolitenessAdapter,
    "topic_modeling_analyzer": TopicModelingAdapter,
    "cultural_context_analyzer": CulturalContextAdapter,
    "empath_analyzer": EmpathAdapter,
    # Behavioral analyzers
    "love_bombing_detector": LoveBombingAdapter,
    "power_dynamics_analyzer": PowerDynamicsAdapter,
    "conflict_resolution_analyzer": ConflictResolutionAdapter,
    "reciprocity_analyzer": ReciprocityAdapter,
    "coercion_tactics_analyzer": CoercionTacticsAdapter,
    "boundary_violation_tracker": BoundaryViolationAdapter,
    "social_network_analyzer": SocialNetworkAdapter,
    "digital_footprint_analyzer": DigitalFootprintAdapter,
    "substance_reference_detector": SubstanceReferenceAdapter,
    # Note: Additional adapters added below after their class definitions
}


class StressIndicatorAdapter(BaseAdapter):
    """
    Adapter for StressIndicatorAnalyzer output.

    Maps stress indicators to unified format with Maslach Burnout Inventory
    dimensions and Holmes-Rahe stress scale integration.
    """

    @classmethod
    def to_unified(
        cls,
        analysis_result: Dict[str, Any],
        messages: Optional[List[Dict]] = None,
        processing_time_ms: float = 0.0
    ) -> UnifiedNLPOutput:
        """Convert StressIndicatorAnalyzer output to UnifiedNLPOutput."""
        # Handle both dict and object results
        stress_indicators = analysis_result.get('stress_indicators_by_speaker', {})
        stress_profiles = analysis_result.get('stress_profiles', {})
        summary = analysis_result.get('summary', {})

        # Build detected patterns from all indicators
        detected_patterns = []
        all_severities = []
        all_confidences = []

        for speaker, indicators in stress_indicators.items():
            for ind in indicators:
                # Handle both dataclass and dict
                if hasattr(ind, '__dict__'):
                    indicator_type = getattr(ind, 'indicator_type', 'unknown')
                    stress_category = getattr(ind, 'stress_category', 'general')
                    text_segment = getattr(ind, 'text_segment', '')
                    message_index = getattr(ind, 'message_index', 0)
                    confidence = getattr(ind, 'confidence', 0.7)
                    severity = getattr(ind, 'severity', 'moderate')
                    evidence = getattr(ind, 'supporting_evidence', [])
                else:
                    indicator_type = ind.get('indicator_type', 'unknown')
                    stress_category = ind.get('stress_category', 'general')
                    text_segment = ind.get('text_segment', '')
                    message_index = ind.get('message_index', 0)
                    confidence = ind.get('confidence', 0.7)
                    severity = ind.get('severity', 'moderate')
                    evidence = ind.get('supporting_evidence', [])

                severity_score = normalize_severity_to_score(severity)
                all_severities.append(severity_score)
                all_confidences.append(confidence)

                pattern = DetectedPattern(
                    pattern_id=f"stress_{indicator_type}_{message_index}",
                    category="stress_indicator",
                    subcategory=indicator_type,
                    matched_text=text_segment[:100] if text_segment else "",
                    context_text=text_segment,
                    severity=severity_score,
                    confidence=confidence,
                    message_index=message_index,
                    speaker=speaker,
                    clinical_framework="Holmes-Rahe Stress Scale / Maslach Burnout Inventory",
                    supporting_evidence=evidence if isinstance(evidence, list) else [str(evidence)],
                    description=f"Stress indicator: {indicator_type.replace('_', ' ').title()} ({stress_category})"
                )
                detected_patterns.append(pattern)

        # Build risk assessment from profiles
        max_stress = 0.0
        burnout_detected = False
        for profile in stress_profiles.values():
            if hasattr(profile, '__dict__'):
                stress_level = getattr(profile, 'overall_stress_level', 0.0)
                burnout = getattr(profile, 'burnout_indicators', 0)
            else:
                stress_level = profile.get('overall_stress_level', 0.0)
                burnout = profile.get('burnout_indicators', 0)
            max_stress = max(max_stress, stress_level)
            if burnout > 0:
                burnout_detected = True

        overall_score = max_stress
        if burnout_detected:
            overall_score = max(overall_score, 0.6)

        risk_assessment = RiskAssessment(
            risk_level=cls.score_to_risk_level(overall_score),
            overall_score=overall_score,
            confidence=sum(all_confidences) / len(all_confidences) if all_confidences else 0.7,
            requires_immediate_action=overall_score > 0.8,
            estimated_urgency="days" if overall_score > 0.6 else "weeks",
            risk_trajectory="stable"
        )

        # Build risk factors from profiles
        risk_factors = []
        protective_factors = []
        for speaker, profile in stress_profiles.items():
            if hasattr(profile, '__dict__'):
                work_stress = getattr(profile, 'work_stress_markers', 0)
                relational_stress = getattr(profile, 'relational_stress_markers', 0)
                financial_stress = getattr(profile, 'financial_stress_markers', 0)
                healthy_coping = getattr(profile, 'healthy_coping_attempts', 0)
                unhealthy_coping = getattr(profile, 'unhealthy_coping_references', 0)
            else:
                work_stress = profile.get('work_stress_markers', 0)
                relational_stress = profile.get('relational_stress_markers', 0)
                financial_stress = profile.get('financial_stress_markers', 0)
                healthy_coping = profile.get('healthy_coping_attempts', 0)
                unhealthy_coping = profile.get('unhealthy_coping_references', 0)

            if work_stress > 2:
                risk_factors.append(RiskFactor(
                    factor="Work stress", severity=min(work_stress / 5, 1.0),
                    evidence=f"{work_stress} work stress markers"
                ))
            if relational_stress > 2:
                risk_factors.append(RiskFactor(
                    factor="Relational stress", severity=min(relational_stress / 5, 1.0),
                    evidence=f"{relational_stress} relational stress markers"
                ))
            if financial_stress > 1:
                risk_factors.append(RiskFactor(
                    factor="Financial stress", severity=min(financial_stress / 3, 1.0),
                    evidence=f"{financial_stress} financial stress markers"
                ))
            if healthy_coping > 0:
                protective_factors.append(ProtectiveFactor(
                    factor="Healthy coping strategies", strength=min(healthy_coping / 3, 1.0),
                    evidence=f"{healthy_coping} healthy coping attempts"
                ))

        risk_assessment.risk_factors = risk_factors
        risk_assessment.protective_factors = protective_factors

        # Build clinical indicators with Maslach dimensions
        clinical_indicators = ClinicalIndicators()
        for speaker, profile in stress_profiles.items():
            if hasattr(profile, '__dict__'):
                emotional_exhaustion = getattr(profile, 'emotional_exhaustion', 0.0)
                depersonalization = getattr(profile, 'depersonalization_cynicism', 0.0)
                reduced_accomplishment = getattr(profile, 'reduced_personal_accomplishment', 0.0)
                burnout_stage = getattr(profile, 'burnout_stage', 'no_burnout')
            else:
                emotional_exhaustion = profile.get('emotional_exhaustion', 0.0)
                depersonalization = profile.get('depersonalization_cynicism', 0.0)
                reduced_accomplishment = profile.get('reduced_personal_accomplishment', 0.0)
                burnout_stage = profile.get('burnout_stage', 'no_burnout')

            clinical_indicators.dsm5_criteria[f"burnout_{speaker}"] = {
                "criterion_code": "MBI",
                "criterion_name": "Maslach Burnout Inventory",
                "emotional_exhaustion": emotional_exhaustion,
                "depersonalization": depersonalization,
                "reduced_accomplishment": reduced_accomplishment,
                "stage": burnout_stage
            }

        # Build speaker profiles
        speaker_profiles_unified = {}
        for speaker, profile in stress_profiles.items():
            if hasattr(profile, '__dict__'):
                stress_level = getattr(profile, 'overall_stress_level', 0.0)
                perceived_severity = getattr(profile, 'perceived_stress_severity', 'none')
                burnout_ind = getattr(profile, 'burnout_indicators', 0)
                stress_chronicity = getattr(profile, 'stress_chronicity', 'acute')
                stress_response = getattr(profile, 'stress_response_type', None)
                allostatic = getattr(profile, 'allostatic_load_score', 0.0)
            else:
                stress_level = profile.get('overall_stress_level', 0.0)
                perceived_severity = profile.get('perceived_stress_severity', 'none')
                burnout_ind = profile.get('burnout_indicators', 0)
                stress_chronicity = profile.get('stress_chronicity', 'acute')
                stress_response = profile.get('stress_response_type')
                allostatic = profile.get('allostatic_load_score', 0.0)

            speaker_profiles_unified[speaker] = SpeakerProfile(
                speaker_name=speaker,
                pattern_count=len([i for i in stress_indicators.get(speaker, [])]),
                risk_level=cls.score_to_risk_level(stress_level),
                primary_concerns=[
                    f"Stress severity: {perceived_severity}",
                    f"Burnout indicators: {burnout_ind}",
                    f"Stress chronicity: {stress_chronicity}"
                ],
                profile_specific_data={
                    "overall_stress_level": stress_level,
                    "perceived_stress_severity": perceived_severity,
                    "burnout_indicators": burnout_ind,
                    "stress_chronicity": stress_chronicity,
                    "stress_response_type": stress_response,
                    "allostatic_load_score": allostatic
                }
            )

        # Build category scores
        category_scores = {}
        for profile in stress_profiles.values():
            if hasattr(profile, '__dict__'):
                work = getattr(profile, 'work_stress_markers', 0)
                relational = getattr(profile, 'relational_stress_markers', 0)
                financial = getattr(profile, 'financial_stress_markers', 0)
            else:
                work = profile.get('work_stress_markers', 0)
                relational = profile.get('relational_stress_markers', 0)
                financial = profile.get('financial_stress_markers', 0)
            category_scores["work_stress"] = max(category_scores.get("work_stress", 0), min(work / 5, 1.0))
            category_scores["relational_stress"] = max(category_scores.get("relational_stress", 0), min(relational / 5, 1.0))
            category_scores["financial_stress"] = max(category_scores.get("financial_stress", 0), min(financial / 3, 1.0))

        # Build findings
        findings = Findings(
            detected_patterns=detected_patterns,
            category_scores=category_scores,
            primary_findings=[
                f"Total speakers analyzed: {summary.get('total_speakers_analyzed', 0)}",
                f"High stress speakers: {summary.get('high_stress_speakers', 0)}",
                f"Average stress level: {summary.get('avg_stress_level', 0):.2f}",
                f"Speakers with burnout indicators: {summary.get('speakers_showing_burnout_indicators', 0)}"
            ],
            total_pattern_count=len(detected_patterns)
        )

        # Build recommendations based on stress level
        recommendations = None
        if overall_score > 0.3:
            interventions = []
            if burnout_detected:
                interventions.append(TherapeuticIntervention(
                    intervention="Burnout prevention program",
                    modality="Occupational Health",
                    target="Work-life balance"
                ))
            interventions.append(TherapeuticIntervention(
                intervention="Stress management techniques",
                modality="CBT/DBT",
                target="Stress reduction"
            ))
            recommendations = Recommendations(
                immediate_actions=["Assess immediate stressors", "Evaluate support needs"] if overall_score > 0.6 else [],
                therapeutic_interventions=interventions,
                safety_planning=["Identify stress triggers", "Develop coping toolkit"],
                monitoring_frequency="weekly" if overall_score > 0.5 else "as_needed"
            )

        # Build processing metadata
        processing_metadata = ProcessingMetadata(
            processing_time_ms=processing_time_ms,
            model_version="1.0.0",
            patterns_matched=len(detected_patterns),
            messages_analyzed=len(messages) if messages else 0
        )

        return UnifiedNLPOutput(
            analyzer_type="stress_indicator_analyzer",
            processing_metadata=processing_metadata,
            findings=findings,
            risk_assessment=risk_assessment,
            clinical_indicators=clinical_indicators,
            recommendations=recommendations,
            speaker_profiles=speaker_profiles_unified,
            extensions={
                "summary": summary,
                "burnout_detected": burnout_detected
            }
        )


# Update registry with all adapters defined after the initial registry declaration
ADAPTER_REGISTRY["stress_indicator_analyzer"] = StressIndicatorAdapter
ADAPTER_REGISTRY["emotional_regulation_tracker"] = EmotionalRegulationAdapter
ADAPTER_REGISTRY["person_analyzer"] = PersonAnalyzerAdapter
ADAPTER_REGISTRY["ai_detector"] = AIContentDetectorAdapter
ADAPTER_REGISTRY["ai_content_detector"] = AIContentDetectorAdapter  # Alias
ADAPTER_REGISTRY["temporal_analyzer"] = TemporalAnalyzerAdapter
ADAPTER_REGISTRY["confidence_scorer"] = ConfidenceScorerAdapter
ADAPTER_REGISTRY["psychology_agent"] = PsychologyAgentAdapter
ADAPTER_REGISTRY["longitudinal_tracker"] = LongitudinalTrackerAdapter


def get_adapter(analyzer_type: str) -> Optional[type]:
    """Get adapter class for an analyzer type"""
    return ADAPTER_REGISTRY.get(analyzer_type)


def convert_to_unified(
    analyzer_type: str,
    analysis_result: Dict[str, Any],
    messages: Optional[List[Dict]] = None,
    processing_time_ms: float = 0.0
) -> Optional[UnifiedNLPOutput]:
    """
    Convert any analyzer output to unified format using appropriate adapter.

    Args:
        analyzer_type: Type of analyzer (e.g., "cognitive_distortion_detector")
        analysis_result: Output from the analyzer
        messages: Original messages (optional)
        processing_time_ms: Processing time (optional)

    Returns:
        UnifiedNLPOutput or None if no adapter found
    """
    adapter_class = get_adapter(analyzer_type)
    if adapter_class:
        return adapter_class.to_unified(analysis_result, messages, processing_time_ms)
    else:
        logger.warning(f"No adapter found for analyzer type: {analyzer_type}")
        return None


__all__ = [
    "BaseAdapter",
    # Clinical/Safety adapters
    "CognitiveDistortionAdapter",
    "TraumaLanguageAdapter",
    "SelfHarmIndicatorAdapter",
    "SentimentAnalyzerAdapter",
    "AttachmentStyleAdapter",
    "EmotionalRegulationAdapter",
    # Linguistic adapters
    "LinguisticComplexityAdapter",
    "LinguisticMirroringAdapter",
    "PolitenessAdapter",
    "TopicModelingAdapter",
    "CulturalContextAdapter",
    "EmpathAdapter",
    # Behavioral/Contextual adapters
    "SocialNetworkAdapter",
    "DigitalFootprintAdapter",
    "SubstanceReferenceAdapter",
    "StressIndicatorAdapter",
    # Relationship/Interpersonal adapters
    "ConflictResolutionAdapter",
    "ReciprocityAdapter",
    "CoercionTacticsAdapter",
    "BoundaryViolationAdapter",
    "LoveBombingAdapter",
    "PowerDynamicsAdapter",
    # Core analysis adapters
    "ManipulationDetectorAdapter",
    "DeceptionAnalyzerAdapter",
    "GroomingDetectorAdapter",
    "IntentClassifierAdapter",
    "RiskScorerAdapter",
    # Utility/Support adapters
    "PersonAnalyzerAdapter",
    "AIContentDetectorAdapter",
    "TemporalAnalyzerAdapter",
    "ConfidenceScorerAdapter",
    "PsychologyAgentAdapter",
    "LongitudinalTrackerAdapter",
    # Registry and utilities
    "ADAPTER_REGISTRY",
    "get_adapter",
    "convert_to_unified"
]
