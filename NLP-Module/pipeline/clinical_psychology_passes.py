#!/usr/bin/env python3
"""
Clinical Psychology NLP Passes (Passes 21-25)

Integrates 5 clinical-grade NLP modules for psychological assessment:

Pass 21: Cognitive Distortion Analysis
Pass 22: Attachment Style Assessment
Pass 23: Emotional Regulation Evaluation
Pass 24: Trauma Language Detection
Pass 25: Stress Indicator Analysis

These passes provide clinical-level psychological insights aligned with DSM-5,
CBT frameworks, and attachment theory for comprehensive psychological profiling.

Note: Passes 21-23 can run in parallel (psychological dimensions).
Pass 24 and 25 are independent but can run in parallel with others.
"""

import logging
from typing import Dict, List, Any, Optional

from .base_pass import BasePass, PassGroup

logger = logging.getLogger(__name__)


class Pass21_CognitiveDistortionAnalysis(BasePass):
    """
    Pass 21: Cognitive Distortion Analysis

    Identifies cognitive distortions using CBT framework (David Burns).
    Detects all 15 cognitive distortion patterns, severity staging,
    core beliefs, and cognitive flexibility impacts.

    Modules: cognitive_distortion_detector.py
    """

    def __init__(self, cognitive_distortion_detector, cache_manager=None):
        super().__init__(
            pass_number=21,
            pass_name="Cognitive Distortion Analysis",
            pass_group=PassGroup.PERSON_CENTRIC,
            cache_manager=cache_manager,
            dependencies=[]  # Independent pass, can run in parallel
        )
        self.cognitive_distortion_detector = cognitive_distortion_detector

    def _execute_pass(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        """Execute cognitive distortion analysis"""
        logger.info(f"  Analyzing {len(messages)} messages for cognitive distortions")

        # Process each message for cognitive distortions
        distortion_results = []
        for msg in messages:
            try:
                text = msg.get('text', '')
                if not text:
                    continue

                # Analyze message for distortions
                result = self.cognitive_distortion_detector.analyze(text)
                distortion_results.append({
                    'message_index': msg.get('index', 0),
                    'sender': msg.get('sender', 'unknown'),
                    'distortions': result
                })
            except Exception as e:
                logger.warning(f"  Cognitive distortion analysis failed for message: {e}")
                continue

        # Aggregate results across all messages
        aggregated = self._aggregate_distortion_results(distortion_results)

        print(f"  Cognitive Distortions Detected: {aggregated['total_distortions']}")
        return aggregated

    def _aggregate_distortion_results(self, results: List[Dict]) -> Dict[str, Any]:
        """Aggregate distortion results across messages"""
        total_distortions = 0
        distortion_types = {}
        avg_severity = "none"
        speaker_profiles = {}

        for result in results:
            distortions = result.get('distortions', {})
            total_distortions += distortions.get('count', 0)

            # Track by speaker
            speaker = result.get('sender', 'unknown')
            if speaker not in speaker_profiles:
                speaker_profiles[speaker] = {
                    'distortion_count': 0,
                    'types': {},
                    'avg_severity': 'none',
                    'cognitive_flexibility': 0.5
                }

            speaker_profiles[speaker]['distortion_count'] += distortions.get('count', 0)

            # Count distortion types
            for dtype in distortions.get('types', []):
                distortion_types[dtype] = distortion_types.get(dtype, 0) + 1
                speaker_profiles[speaker]['types'][dtype] = \
                    speaker_profiles[speaker]['types'].get(dtype, 0) + 1

        return {
            'total_distortions': total_distortions,
            'distortion_types': distortion_types,
            'average_severity': avg_severity,
            'speaker_profiles': speaker_profiles,
            'message_count': len(results),
            'success': True
        }

    def _get_fallback_result(self) -> Dict[str, Any]:
        """Fallback for cognitive distortion analysis failure"""
        return {
            'total_distortions': 0,
            'distortion_types': {},
            'average_severity': 'none',
            'speaker_profiles': {},
            'message_count': 0,
            'success': False,
            'error': 'Cognitive distortion analysis failed'
        }


class Pass22_AttachmentStyleAssessment(BasePass):
    """
    Pass 22: Attachment Style Assessment

    Analyzes attachment patterns using ECR-R framework.
    Detects secure, anxious, avoidant, and disorganized attachment styles
    with relationship patterns and attachment injuries.

    Modules: attachment_style_analyzer.py
    """

    def __init__(self, attachment_style_analyzer, cache_manager=None):
        super().__init__(
            pass_number=22,
            pass_name="Attachment Style Assessment",
            pass_group=PassGroup.PERSON_CENTRIC,
            cache_manager=cache_manager,
            dependencies=[]  # Independent pass, can run in parallel with 21, 23
        )
        self.attachment_style_analyzer = attachment_style_analyzer

    def _execute_pass(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        """Execute attachment style assessment"""
        logger.info(f"  Analyzing {len(messages)} messages for attachment patterns")

        # Analyze attachment patterns
        attachment_results = []
        for msg in messages:
            try:
                text = msg.get('text', '')
                if not text:
                    continue

                result = self.attachment_style_analyzer.analyze(text)
                attachment_results.append({
                    'message_index': msg.get('index', 0),
                    'sender': msg.get('sender', 'unknown'),
                    'attachment_data': result
                })
            except Exception as e:
                logger.warning(f"  Attachment analysis failed for message: {e}")
                continue

        # Aggregate results
        aggregated = self._aggregate_attachment_results(attachment_results)

        print(f"  Attachment Styles Analyzed: {len(aggregated['speaker_profiles'])} speakers")
        return aggregated

    def _aggregate_attachment_results(self, results: List[Dict]) -> Dict[str, Any]:
        """Aggregate attachment analysis results with ECR-R quadrant classification (P1-003 fix)

        ISSUE-FUNC-004 FIX: Now properly extracts ECR-R scores from attachment_data
        returned by attachment_style_analyzer, instead of using default values.
        """
        speaker_profiles = {}
        overall_primary_style = "unknown"

        # Track accumulated values per speaker for averaging
        speaker_accumulators = {}

        for result in results:
            speaker = result.get('sender', 'unknown')
            attachment_data = result.get('attachment_data', {})

            if speaker not in speaker_profiles:
                speaker_profiles[speaker] = {
                    'primary_style': 'unknown',
                    'style_scores': {},
                    'ecr_r_anxiety': 0.0,
                    'ecr_r_avoidance': 0.0,
                    'attachment_injuries': 0,
                    'message_count': 0,
                    # ECR-R Quadrant Classification (P1-003 fix)
                    'ecr_r_quadrant': 'secure',
                    'ecr_r_quadrant_confidence': 0.0,
                    'ecr_r_anxiety_scaled': 2.5,
                    'ecr_r_avoidance_scaled': 2.5,
                    'ecr_r_model_of_self': 1.0,
                    'ecr_r_model_of_other': 1.0,
                }
                speaker_accumulators[speaker] = {
                    'anxiety_scores': [],
                    'avoidance_scores': [],
                    'anxiety_scaled_scores': [],
                    'avoidance_scaled_scores': [],
                    'quadrant_confidence_scores': [],
                    'model_of_self_scores': [],
                    'model_of_other_scores': [],
                    'secure_count': 0,
                    'anxious_count': 0,
                    'avoidant_count': 0,
                    'disorganized_count': 0,
                    'injury_count': 0,
                    'quadrant_votes': {},
                }

            speaker_profiles[speaker]['message_count'] += 1
            accum = speaker_accumulators[speaker]

            # ISSUE-FUNC-004 FIX: Extract calculated values from attachment_data
            # The attachment_data comes from the analyzer and may contain:
            # - Direct AttachmentProfile fields if returning profile dict
            # - Or indicators if returning raw detection results

            if attachment_data:
                # Handle AttachmentProfile-style data (from analyze_attachment_styles)
                if 'ecr_r_anxiety' in attachment_data:
                    accum['anxiety_scores'].append(attachment_data.get('ecr_r_anxiety', 0.0))
                if 'ecr_r_avoidance' in attachment_data:
                    accum['avoidance_scores'].append(attachment_data.get('ecr_r_avoidance', 0.0))
                if 'ecr_r_anxiety_scaled' in attachment_data:
                    accum['anxiety_scaled_scores'].append(attachment_data.get('ecr_r_anxiety_scaled', 2.5))
                if 'ecr_r_avoidance_scaled' in attachment_data:
                    accum['avoidance_scaled_scores'].append(attachment_data.get('ecr_r_avoidance_scaled', 2.5))
                if 'ecr_r_quadrant_confidence' in attachment_data:
                    accum['quadrant_confidence_scores'].append(attachment_data.get('ecr_r_quadrant_confidence', 0.0))
                if 'ecr_r_model_of_self' in attachment_data:
                    accum['model_of_self_scores'].append(attachment_data.get('ecr_r_model_of_self', 1.0))
                if 'ecr_r_model_of_other' in attachment_data:
                    accum['model_of_other_scores'].append(attachment_data.get('ecr_r_model_of_other', 1.0))

                # Track quadrant votes for majority classification
                quadrant = attachment_data.get('ecr_r_quadrant', 'secure')
                accum['quadrant_votes'][quadrant] = accum['quadrant_votes'].get(quadrant, 0) + 1

                # Track style indicator counts
                accum['secure_count'] += attachment_data.get('secure_indicators', 0)
                accum['anxious_count'] += attachment_data.get('anxious_indicators', 0)
                accum['avoidant_count'] += attachment_data.get('avoidant_indicators', 0)
                accum['disorganized_count'] += attachment_data.get('disorganized_indicators', 0)
                accum['injury_count'] += attachment_data.get('relationship_injury_markers', 0)

                # Extract style scores if provided
                if 'style_scores' in attachment_data:
                    for style, score in attachment_data.get('style_scores', {}).items():
                        if style not in speaker_profiles[speaker]['style_scores']:
                            speaker_profiles[speaker]['style_scores'][style] = []
                        if isinstance(speaker_profiles[speaker]['style_scores'][style], list):
                            speaker_profiles[speaker]['style_scores'][style].append(score)

                # Track primary style
                if 'primary_style' in attachment_data and attachment_data['primary_style'] != 'unknown':
                    speaker_profiles[speaker]['primary_style'] = attachment_data['primary_style']

        # Aggregate accumulated values into final profiles
        for speaker, accum in speaker_accumulators.items():
            profile = speaker_profiles[speaker]

            # Average ECR-R dimensions (ISSUE-FUNC-004 FIX: use calculated values)
            if accum['anxiety_scores']:
                profile['ecr_r_anxiety'] = sum(accum['anxiety_scores']) / len(accum['anxiety_scores'])
            if accum['avoidance_scores']:
                profile['ecr_r_avoidance'] = sum(accum['avoidance_scores']) / len(accum['avoidance_scores'])
            if accum['anxiety_scaled_scores']:
                profile['ecr_r_anxiety_scaled'] = sum(accum['anxiety_scaled_scores']) / len(accum['anxiety_scaled_scores'])
            if accum['avoidance_scaled_scores']:
                profile['ecr_r_avoidance_scaled'] = sum(accum['avoidance_scaled_scores']) / len(accum['avoidance_scaled_scores'])
            if accum['quadrant_confidence_scores']:
                profile['ecr_r_quadrant_confidence'] = sum(accum['quadrant_confidence_scores']) / len(accum['quadrant_confidence_scores'])
            if accum['model_of_self_scores']:
                profile['ecr_r_model_of_self'] = sum(accum['model_of_self_scores']) / len(accum['model_of_self_scores'])
            if accum['model_of_other_scores']:
                profile['ecr_r_model_of_other'] = sum(accum['model_of_other_scores']) / len(accum['model_of_other_scores'])

            # Determine quadrant by majority vote (ISSUE-FUNC-004 FIX)
            if accum['quadrant_votes']:
                profile['ecr_r_quadrant'] = max(accum['quadrant_votes'], key=accum['quadrant_votes'].get)

            # Set attachment injuries
            profile['attachment_injuries'] = accum['injury_count']

            # Average style scores
            for style, scores in profile['style_scores'].items():
                if isinstance(scores, list) and scores:
                    profile['style_scores'][style] = sum(scores) / len(scores)

            # Determine primary style from indicator counts if not already set
            if profile['primary_style'] == 'unknown':
                style_counts = {
                    'secure': accum['secure_count'],
                    'anxious': accum['anxious_count'],
                    'avoidant': accum['avoidant_count'],
                    'disorganized': accum['disorganized_count'],
                }
                if any(style_counts.values()):
                    profile['primary_style'] = max(style_counts, key=style_counts.get)

        # Count quadrant distribution
        quadrant_counts = {}
        for profile in speaker_profiles.values():
            quadrant = profile.get('ecr_r_quadrant', 'secure')
            quadrant_counts[quadrant] = quadrant_counts.get(quadrant, 0) + 1

        # Determine overall primary style
        all_styles = [p['primary_style'] for p in speaker_profiles.values() if p['primary_style'] != 'unknown']
        if all_styles:
            from collections import Counter
            overall_primary_style = Counter(all_styles).most_common(1)[0][0]

        return {
            'speaker_profiles': speaker_profiles,
            'overall_primary_style': overall_primary_style,
            'total_speakers': len(speaker_profiles),
            'attachment_injury_count': sum(
                p.get('attachment_injuries', 0) for p in speaker_profiles.values()
            ),
            # ECR-R Quadrant Classification (P1-003 fix)
            'ecr_r_quadrant_distribution': quadrant_counts,
            'success': True
        }

    def _get_fallback_result(self) -> Dict[str, Any]:
        """Fallback for attachment analysis failure"""
        return {
            'speaker_profiles': {},
            'overall_primary_style': 'unknown',
            'total_speakers': 0,
            'attachment_injury_count': 0,
            'success': False,
            'error': 'Attachment style analysis failed'
        }


class Pass23_EmotionalRegulationEvaluation(BasePass):
    """
    Pass 23: Emotional Regulation Evaluation

    Analyzes emotional regulation capacity, volatility, and coping patterns
    using DBT skills framework. Detects emotional granularity, alexithymia,
    emotion suppression, and affect tolerance.

    Modules: emotional_regulation_tracker.py
    """

    def __init__(self, emotional_regulation_tracker, cache_manager=None):
        super().__init__(
            pass_number=23,
            pass_name="Emotional Regulation Evaluation",
            pass_group=PassGroup.PERSON_CENTRIC,
            cache_manager=cache_manager,
            dependencies=[]  # Independent pass, can run in parallel with 21, 22
        )
        self.emotional_regulation_tracker = emotional_regulation_tracker

    def _execute_pass(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        """Execute emotional regulation evaluation"""
        logger.info(f"  Analyzing {len(messages)} messages for emotional regulation")

        # Analyze emotional regulation
        regulation_results = []
        for msg in messages:
            try:
                text = msg.get('text', '')
                if not text:
                    continue

                result = self.emotional_regulation_tracker.analyze(text)
                regulation_results.append({
                    'message_index': msg.get('index', 0),
                    'sender': msg.get('sender', 'unknown'),
                    'regulation_data': result
                })
            except Exception as e:
                logger.warning(f"  Emotional regulation analysis failed for message: {e}")
                continue

        # Aggregate results
        aggregated = self._aggregate_regulation_results(regulation_results)

        print(f"  Emotional Regulation Profiles: {aggregated['total_speakers']} speakers")
        return aggregated

    def _aggregate_regulation_results(self, results: List[Dict]) -> Dict[str, Any]:
        """Aggregate emotional regulation results"""
        speaker_profiles = {}
        total_volatility = 0
        total_speakers = 0

        for result in results:
            speaker = result.get('sender', 'unknown')
            regulation_data = result.get('regulation_data', {})

            if speaker not in speaker_profiles:
                speaker_profiles[speaker] = {
                    'overall_volatility': 0.0,
                    'recovery_capability': 0.5,
                    'emotional_flexibility': 0.5,
                    'coping_strategies': {},
                    'regulation_success_rate': 0.0,
                    'message_count': 0
                }
                total_speakers += 1

            speaker_profiles[speaker]['message_count'] += 1

        return {
            'speaker_profiles': speaker_profiles,
            'total_speakers': total_speakers,
            'average_volatility': total_volatility / max(total_speakers, 1),
            'high_volatility_speakers': sum(
                1 for p in speaker_profiles.values()
                if p.get('overall_volatility', 0) > 0.6
            ),
            'success': True
        }

    def _get_fallback_result(self) -> Dict[str, Any]:
        """Fallback for emotional regulation evaluation failure"""
        return {
            'speaker_profiles': {},
            'total_speakers': 0,
            'average_volatility': 0.0,
            'high_volatility_speakers': 0,
            'success': False,
            'error': 'Emotional regulation evaluation failed'
        }


class Pass24_TraumaLanguageDetection(BasePass):
    """
    Pass 24: Trauma Language Detection

    Identifies DSM-5 PTSD criteria, Complex PTSD (ICD-11), trauma types,
    dissociative subtypes, and post-traumatic growth markers using
    trauma-informed care principles.

    Modules: trauma_language_detector.py
    """

    def __init__(self, trauma_language_detector, cache_manager=None):
        super().__init__(
            pass_number=24,
            pass_name="Trauma Language Detection",
            pass_group=PassGroup.PERSON_CENTRIC,
            cache_manager=cache_manager,
            dependencies=[]  # Independent pass
        )
        self.trauma_language_detector = trauma_language_detector

    def _execute_pass(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        """Execute trauma language detection"""
        logger.info(f"  Analyzing {len(messages)} messages for trauma indicators")

        # Analyze trauma language
        trauma_results = []
        for msg in messages:
            try:
                text = msg.get('text', '')
                if not text:
                    continue

                result = self.trauma_language_detector.analyze(text)
                trauma_results.append({
                    'message_index': msg.get('index', 0),
                    'sender': msg.get('sender', 'unknown'),
                    'trauma_data': result
                })
            except Exception as e:
                logger.warning(f"  Trauma analysis failed for message: {e}")
                continue

        # Aggregate results
        aggregated = self._aggregate_trauma_results(trauma_results)

        print(f"  Trauma Indicators Found: {aggregated['total_indicators']}")
        return aggregated

    def _aggregate_trauma_results(self, results: List[Dict]) -> Dict[str, Any]:
        """Aggregate trauma detection results with DSM-5 cluster validation (P1-004 fix)

        ISSUE-FUNC-005 FIX: Now properly extracts DSM-5 cluster criteria from trauma_data
        returned by trauma_language_detector, instead of using default False values.
        """
        speaker_profiles = {}
        total_indicators = 0
        trauma_types = {}

        # Track accumulated values per speaker for aggregation
        speaker_accumulators = {}

        for result in results:
            speaker = result.get('sender', 'unknown')
            trauma_data = result.get('trauma_data', {})

            if speaker not in speaker_profiles:
                speaker_profiles[speaker] = {
                    'trauma_exposure_likelihood': 0.0,
                    'ptsd_symptom_severity': 'none',
                    'complex_trauma_indicators': 0,
                    'dissociation_markers': 0,
                    'hypervigilance_level': 0.0,
                    'message_count': 0,
                    # DSM-5 Cluster Validation (P1-004 fix)
                    'criterion_b_met': False,
                    'criterion_c_met': False,
                    'criterion_d_met': False,
                    'criterion_e_met': False,
                    'dsm5_criterion_met': False,
                    'dsm5_cluster_validation': {},
                    # Additional DSM-5 symptom tracking
                    'criterion_b_count': 0,
                    'criterion_c_count': 0,
                    'criterion_d_count': 0,
                    'criterion_e_count': 0,
                    'dsm5_detected_symptoms': {},
                }
                speaker_accumulators[speaker] = {
                    'trauma_exposure_scores': [],
                    'hypervigilance_scores': [],
                    'dissociation_count': 0,
                    're_experiencing_count': 0,
                    'avoidance_count': 0,
                    'shame_guilt_count': 0,
                    'self_blame_count': 0,
                    'trust_issue_count': 0,
                    'safety_concern_count': 0,
                    'hypervigilance_count': 0,
                    'complex_trauma_count': 0,
                    'ptsd_severity_votes': {},
                }

            speaker_profiles[speaker]['message_count'] += 1
            accum = speaker_accumulators[speaker]

            # ISSUE-FUNC-005 FIX: Extract calculated values from trauma_data
            if trauma_data:
                # Extract TraumaProfile fields if present (from detect_trauma_language)
                if 'trauma_exposure_likelihood' in trauma_data:
                    accum['trauma_exposure_scores'].append(trauma_data.get('trauma_exposure_likelihood', 0.0))
                if 'hypervigilance_level' in trauma_data:
                    accum['hypervigilance_scores'].append(trauma_data.get('hypervigilance_level', 0.0))

                # Track indicator counts for DSM-5 cluster calculation
                accum['dissociation_count'] += trauma_data.get('dissociation_markers', 0)
                accum['re_experiencing_count'] += trauma_data.get('re_experiencing_markers', 0)
                accum['avoidance_count'] += trauma_data.get('avoidance_markers', 0)
                accum['shame_guilt_count'] += trauma_data.get('shame_guilt_markers', 0)
                accum['self_blame_count'] += trauma_data.get('self_blame_markers', 0)
                accum['trust_issue_count'] += trauma_data.get('trust_issue_markers', 0)
                accum['safety_concern_count'] += trauma_data.get('safety_concern_markers', 0)
                accum['hypervigilance_count'] += trauma_data.get('hypervigilance_markers', 0)
                accum['complex_trauma_count'] += trauma_data.get('complex_trauma_indicators', 0)

                # Extract DSM-5 criteria if pre-calculated (ISSUE-FUNC-005 FIX)
                if 'criterion_b_met' in trauma_data and trauma_data.get('criterion_b_met'):
                    speaker_profiles[speaker]['criterion_b_met'] = True
                if 'criterion_c_met' in trauma_data and trauma_data.get('criterion_c_met'):
                    speaker_profiles[speaker]['criterion_c_met'] = True
                if 'criterion_d_met' in trauma_data and trauma_data.get('criterion_d_met'):
                    speaker_profiles[speaker]['criterion_d_met'] = True
                if 'criterion_e_met' in trauma_data and trauma_data.get('criterion_e_met'):
                    speaker_profiles[speaker]['criterion_e_met'] = True
                if 'dsm5_criterion_met' in trauma_data and trauma_data.get('dsm5_criterion_met'):
                    speaker_profiles[speaker]['dsm5_criterion_met'] = True
                if 'dsm5_cluster_validation' in trauma_data:
                    speaker_profiles[speaker]['dsm5_cluster_validation'] = trauma_data.get('dsm5_cluster_validation', {})
                if 'dsm5_detected_symptoms' in trauma_data:
                    speaker_profiles[speaker]['dsm5_detected_symptoms'] = trauma_data.get('dsm5_detected_symptoms', {})

                # Track PTSD severity votes
                ptsd_severity = trauma_data.get('ptsd_symptom_severity', 'none')
                accum['ptsd_severity_votes'][ptsd_severity] = accum['ptsd_severity_votes'].get(ptsd_severity, 0) + 1

                # Count indicators from raw list if present
                indicators = trauma_data.get('indicators', [])
                speaker_profiles[speaker]['complex_trauma_indicators'] += len(indicators)
                total_indicators += len(indicators)

                # Track trauma types
                if 'trauma_type_classification' in trauma_data:
                    ttype = trauma_data.get('trauma_type_classification', 'none')
                    trauma_types[ttype] = trauma_types.get(ttype, 0) + 1

        # Aggregate accumulated values and compute DSM-5 criteria (ISSUE-FUNC-005 FIX)
        for speaker, accum in speaker_accumulators.items():
            profile = speaker_profiles[speaker]

            # Average trauma exposure likelihood
            if accum['trauma_exposure_scores']:
                profile['trauma_exposure_likelihood'] = sum(accum['trauma_exposure_scores']) / len(accum['trauma_exposure_scores'])

            # Average hypervigilance level
            if accum['hypervigilance_scores']:
                profile['hypervigilance_level'] = sum(accum['hypervigilance_scores']) / len(accum['hypervigilance_scores'])

            # Set dissociation markers
            profile['dissociation_markers'] = accum['dissociation_count']

            # Determine PTSD severity by majority vote
            if accum['ptsd_severity_votes']:
                profile['ptsd_symptom_severity'] = max(accum['ptsd_severity_votes'], key=accum['ptsd_severity_votes'].get)

            # ISSUE-FUNC-005 FIX: Compute DSM-5 cluster validation from indicator counts
            # if not already set from trauma_data
            if not profile['criterion_b_met']:
                # Criterion B: Re-experiencing/Intrusion (need 1+)
                # B1-B5: intrusive memories, nightmares, flashbacks, distress, reactions
                criterion_b_count = accum['re_experiencing_count'] + accum['dissociation_count']
                profile['criterion_b_count'] = criterion_b_count
                profile['criterion_b_met'] = criterion_b_count >= 1

            if not profile['criterion_c_met']:
                # Criterion C: Avoidance (need 1+)
                # C1-C2: avoidance of internal/external reminders
                criterion_c_count = accum['avoidance_count']
                profile['criterion_c_count'] = criterion_c_count
                profile['criterion_c_met'] = criterion_c_count >= 1

            if not profile['criterion_d_met']:
                # Criterion D: Negative alterations in cognition/mood (need 2+)
                # D1-D7: amnesia, negative beliefs, distorted cognitions, emotions, etc.
                criterion_d_count = (
                    accum['shame_guilt_count'] +
                    accum['self_blame_count'] +
                    accum['trust_issue_count']
                )
                profile['criterion_d_count'] = criterion_d_count
                profile['criterion_d_met'] = criterion_d_count >= 2

            if not profile['criterion_e_met']:
                # Criterion E: Arousal/Reactivity (need 2+)
                # E1-E6: irritability, recklessness, hypervigilance, startle, etc.
                criterion_e_count = (
                    accum['hypervigilance_count'] +
                    accum['safety_concern_count']
                )
                profile['criterion_e_count'] = criterion_e_count
                profile['criterion_e_met'] = criterion_e_count >= 2

            # ISSUE-FUNC-005 FIX: Compute overall DSM-5 criterion met
            # PTSD diagnosis requires ALL clusters to meet minimum thresholds
            if not profile['dsm5_criterion_met']:
                profile['dsm5_criterion_met'] = (
                    profile['criterion_b_met'] and
                    profile['criterion_c_met'] and
                    profile['criterion_d_met'] and
                    profile['criterion_e_met']
                )

            # Populate cluster validation dict if not already set
            if not profile['dsm5_cluster_validation']:
                profile['dsm5_cluster_validation'] = {
                    'B_intrusion': profile['criterion_b_met'],
                    'C_avoidance': profile['criterion_c_met'],
                    'D_negative_cognition': profile['criterion_d_met'],
                    'E_arousal': profile['criterion_e_met'],
                }

            # Track complex trauma indicators
            profile['complex_trauma_indicators'] = max(profile['complex_trauma_indicators'], accum['complex_trauma_count'])

        # DSM-5 cluster statistics (P1-004 fix)
        dsm5_criteria_met_count = sum(
            1 for p in speaker_profiles.values()
            if p.get('dsm5_criterion_met', False)
        )

        cluster_b_met = sum(1 for p in speaker_profiles.values() if p.get('criterion_b_met', False))
        cluster_c_met = sum(1 for p in speaker_profiles.values() if p.get('criterion_c_met', False))
        cluster_d_met = sum(1 for p in speaker_profiles.values() if p.get('criterion_d_met', False))
        cluster_e_met = sum(1 for p in speaker_profiles.values() if p.get('criterion_e_met', False))

        return {
            'speaker_profiles': speaker_profiles,
            'total_indicators': total_indicators,
            'trauma_types_detected': trauma_types,
            'speakers_with_trauma_indicators': sum(
                1 for p in speaker_profiles.values()
                if p.get('complex_trauma_indicators', 0) > 0
            ),
            # DSM-5 Cluster Validation (P1-004 fix)
            'dsm5_criteria_met_speakers': dsm5_criteria_met_count,
            'dsm5_cluster_statistics': {
                'B_intrusion_met': cluster_b_met,
                'C_avoidance_met': cluster_c_met,
                'D_negative_cognition_met': cluster_d_met,
                'E_arousal_met': cluster_e_met,
            },
            'success': True
        }

    def _get_fallback_result(self) -> Dict[str, Any]:
        """Fallback for trauma detection failure"""
        return {
            'speaker_profiles': {},
            'total_indicators': 0,
            'trauma_types_detected': {},
            'speakers_with_trauma_indicators': 0,
            'success': False,
            'error': 'Trauma language detection failed'
        }


class Pass25_StressIndicatorAnalysis(BasePass):
    """
    Pass 25: Stress Indicator Analysis

    Identifies stress markers using Holmes-Rahe adaptation, chronic vs acute
    stress differentiation, stress response types (fight/flight/freeze/fawn),
    and Maslach burnout stages.

    Modules: stress_indicator_analyzer.py
    """

    def __init__(self, stress_indicator_analyzer, cache_manager=None):
        super().__init__(
            pass_number=25,
            pass_name="Stress Indicator Analysis",
            pass_group=PassGroup.PERSON_CENTRIC,
            cache_manager=cache_manager,
            dependencies=[]  # Independent pass
        )
        self.stress_indicator_analyzer = stress_indicator_analyzer

    def _execute_pass(self, messages: List[Dict], **kwargs) -> Dict[str, Any]:
        """Execute stress indicator analysis with MBI burnout scoring.

        This pass uses the StressIndicatorAnalyzer which integrates:
        - Pattern-based stress detection (urgency, overwhelm, coping, etc.)
        - Clinical MBI (Maslach Burnout Inventory) scoring for burnout_stage
        - Stress response type detection (fight/flight/freeze/fawn)
        """
        logger.info(f"  Analyzing {len(messages)} messages for stress indicators")

        try:
            # Use the analyzer's main method which handles MBI integration
            # This processes all messages together to get proper per-speaker profiles
            result = self.stress_indicator_analyzer.analyze_stress_indicators(messages)

            # Extract the relevant data for the pass result
            aggregated = {
                'speaker_profiles': {},
                'total_speakers': len(result.get('stress_profiles', {})),
                'average_stress_level': 0.0,
                'high_stress_speakers': 0,
                'burnout_count': 0,
                'success': True
            }

            # Convert StressProfile objects to dicts with MBI fields
            total_stress = 0.0
            for speaker, profile in result.get('stress_profiles', {}).items():
                profile_dict = {
                    'overall_stress_level': profile.overall_stress_level,
                    'perceived_stress_severity': profile.perceived_stress_severity,
                    'stress_response_type': profile.stress_response_type,
                    'burnout_stage': profile.burnout_stage,
                    'burnout_severity': profile.burnout_severity,
                    'adaptive_coping_ratio': profile.adaptive_coping_ratio,
                    'message_count': profile.health_concern_mentions + profile.sleep_issue_indicators + profile.external_pressure_count,
                    # MBI dimension scores (0-1 normalized)
                    'emotional_exhaustion': profile.emotional_exhaustion,
                    'depersonalization_cynicism': profile.depersonalization_cynicism,
                    'reduced_personal_accomplishment': profile.reduced_personal_accomplishment,
                    'allostatic_load_score': profile.allostatic_load_score,
                    # Additional stress markers
                    'work_stress_markers': profile.work_stress_markers,
                    'relational_stress_markers': profile.relational_stress_markers,
                    'financial_stress_markers': profile.financial_stress_markers,
                    'burnout_indicators': profile.burnout_indicators,
                }
                aggregated['speaker_profiles'][speaker] = profile_dict
                total_stress += profile.overall_stress_level

                if profile.overall_stress_level > 0.6:
                    aggregated['high_stress_speakers'] += 1
                if profile.burnout_stage not in ['no_burnout', None]:
                    aggregated['burnout_count'] += 1

            if aggregated['total_speakers'] > 0:
                aggregated['average_stress_level'] = total_stress / aggregated['total_speakers']

            print(f"  Stress Profiles Created: {aggregated['total_speakers']} speakers")
            return aggregated

        except Exception as e:
            logger.warning(f"  Stress analysis failed: {e}")
            return self._get_fallback_result()

    def _aggregate_stress_results(self, results: List[Dict]) -> Dict[str, Any]:
        """Aggregate stress analysis results"""
        speaker_profiles = {}
        total_stress_level = 0.0
        burnout_speakers = 0

        for result in results:
            speaker = result.get('sender', 'unknown')
            stress_data = result.get('stress_data', {})

            if speaker not in speaker_profiles:
                speaker_profiles[speaker] = {
                    'overall_stress_level': 0.0,
                    'perceived_stress_severity': 'none',
                    'stress_response_type': None,
                    'burnout_stage': 'no_burnout',
                    'adaptive_coping_ratio': 0.5,
                    'message_count': 0
                }

            speaker_profiles[speaker]['message_count'] += 1

        return {
            'speaker_profiles': speaker_profiles,
            'total_speakers': len(speaker_profiles),
            'average_stress_level': total_stress_level / max(len(speaker_profiles), 1),
            'high_stress_speakers': sum(
                1 for p in speaker_profiles.values()
                if p.get('overall_stress_level', 0) > 0.6
            ),
            'burnout_count': burnout_speakers,
            'success': True
        }

    def _get_fallback_result(self) -> Dict[str, Any]:
        """Fallback for stress analysis failure"""
        return {
            'speaker_profiles': {},
            'total_speakers': 0,
            'average_stress_level': 0.0,
            'high_stress_speakers': 0,
            'burnout_count': 0,
            'success': False,
            'error': 'Stress indicator analysis failed'
        }
