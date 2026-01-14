#!/usr/bin/env python3
"""
Pass Ordering Configuration (P2-001 Resolution)

Optimizes pass execution order to ensure clinical psychology passes run
before behavioral analysis passes. This ensures clinical context is
available to inform behavioral risk assessments.

OPTIMIZED PASS ORDER:
---------------------
Phase 1: Data Preparation (Passes 1-3)
  1. Data Validation
  2. Sentiment Analysis
  3. Emotional Dynamics

Phase 2: Clinical Context (Passes 21-25) - MOVED EARLIER
  21. Cognitive Distortion Analysis
  22. Attachment Style Assessment
  23. Emotional Regulation Evaluation
  24. Trauma Language Detection
  25. Stress Indicator Analysis

Phase 3: Behavioral Detection (Passes 4-6)
  4. Grooming Detection
  5. Manipulation Detection
  6. Deception Analysis

Phase 4: Communication Analysis (Passes 7-8)
  7. Intent Classification
  8. Risk Assessment (now informed by clinical context)

Phase 5: Temporal Analysis (Passes 9-10)
  9. Timeline Analysis
  10. Contextual Insights

Phase 6: Person-Centric Analysis (Passes 11-15)
  11. Person Identification
  12. Interaction Mapping
  13. Gaslighting Detection
  14. Relationship Analysis
  15. Intervention Recommendations

Phase 7: Advanced Analysis (Passes 16-20)
  16. Language Pattern Analysis
  17. Cross-Validation
  18. Pattern Correlation
  19. Anomaly Detection
  20. Final Confidence Assessment

Phase 8: Advanced Linguistic (Passes 26-35)
  26-35. Advanced linguistic analysis passes
"""

import logging
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum

from .base_pass import PassGroup

logger = logging.getLogger(__name__)


class ExecutionPhase(Enum):
    """Execution phases for pass ordering"""
    DATA_PREPARATION = 1
    CLINICAL_CONTEXT = 2     # Moved earlier (was after behavioral)
    BEHAVIORAL_DETECTION = 3
    COMMUNICATION_ANALYSIS = 4
    TEMPORAL_ANALYSIS = 5
    PERSON_CENTRIC = 6
    ADVANCED_ANALYSIS = 7
    ADVANCED_LINGUISTIC = 8


@dataclass
class PassOrderEntry:
    """Entry in the pass ordering configuration"""
    pass_number: int
    pass_name: str
    phase: ExecutionPhase
    parallel_group: Optional[int] = None  # Passes in same group can run parallel
    dependencies: List[int] = field(default_factory=list)
    clinical_context_required: bool = False  # Pass benefits from clinical context
    provides_clinical_context: bool = False  # Pass provides clinical context


# Optimized pass order - clinical passes (21-25) run BEFORE behavioral (4-6)
OPTIMIZED_PASS_ORDER: List[PassOrderEntry] = [
    # Phase 1: Data Preparation
    PassOrderEntry(
        pass_number=1,
        pass_name="Data Validation",
        phase=ExecutionPhase.DATA_PREPARATION,
        parallel_group=None,
        dependencies=[]
    ),
    PassOrderEntry(
        pass_number=2,
        pass_name="Sentiment Analysis",
        phase=ExecutionPhase.DATA_PREPARATION,
        parallel_group=1,
        dependencies=[1]
    ),
    PassOrderEntry(
        pass_number=3,
        pass_name="Emotional Dynamics",
        phase=ExecutionPhase.DATA_PREPARATION,
        parallel_group=1,
        dependencies=[1, 2]
    ),

    # Phase 2: Clinical Context (MOVED EARLIER)
    # These passes now run BEFORE behavioral detection
    PassOrderEntry(
        pass_number=21,
        pass_name="Cognitive Distortion Analysis",
        phase=ExecutionPhase.CLINICAL_CONTEXT,
        parallel_group=2,
        dependencies=[1, 2],  # Needs sentiment for context
        provides_clinical_context=True
    ),
    PassOrderEntry(
        pass_number=22,
        pass_name="Attachment Style Assessment",
        phase=ExecutionPhase.CLINICAL_CONTEXT,
        parallel_group=2,  # Can run parallel with 21, 23
        dependencies=[1, 2],
        provides_clinical_context=True
    ),
    PassOrderEntry(
        pass_number=23,
        pass_name="Emotional Regulation Evaluation",
        phase=ExecutionPhase.CLINICAL_CONTEXT,
        parallel_group=2,  # Can run parallel with 21, 22
        dependencies=[1, 2, 3],  # Needs emotional dynamics
        provides_clinical_context=True
    ),
    PassOrderEntry(
        pass_number=24,
        pass_name="Trauma Language Detection",
        phase=ExecutionPhase.CLINICAL_CONTEXT,
        parallel_group=3,  # New parallel group
        dependencies=[1],
        provides_clinical_context=True
    ),
    PassOrderEntry(
        pass_number=25,
        pass_name="Stress Indicator Analysis",
        phase=ExecutionPhase.CLINICAL_CONTEXT,
        parallel_group=3,  # Can run parallel with 24
        dependencies=[1],
        provides_clinical_context=True
    ),

    # Phase 3: Behavioral Detection (now runs AFTER clinical context)
    PassOrderEntry(
        pass_number=4,
        pass_name="Grooming Detection",
        phase=ExecutionPhase.BEHAVIORAL_DETECTION,
        parallel_group=4,
        dependencies=[1, 2],
        clinical_context_required=True  # Benefits from clinical context
    ),
    PassOrderEntry(
        pass_number=5,
        pass_name="Manipulation Detection",
        phase=ExecutionPhase.BEHAVIORAL_DETECTION,
        parallel_group=4,
        dependencies=[1, 2],
        clinical_context_required=True
    ),
    PassOrderEntry(
        pass_number=6,
        pass_name="Deception Analysis",
        phase=ExecutionPhase.BEHAVIORAL_DETECTION,
        parallel_group=4,
        dependencies=[1, 2],
        clinical_context_required=True
    ),

    # Phase 4: Communication Analysis
    PassOrderEntry(
        pass_number=7,
        pass_name="Intent Classification",
        phase=ExecutionPhase.COMMUNICATION_ANALYSIS,
        parallel_group=None,
        dependencies=[1, 2, 4, 5, 6],
        clinical_context_required=True
    ),
    PassOrderEntry(
        pass_number=8,
        pass_name="Risk Assessment",
        phase=ExecutionPhase.COMMUNICATION_ANALYSIS,
        parallel_group=None,
        dependencies=[1, 2, 4, 5, 6, 7, 21, 22, 23, 24, 25],  # Now includes clinical passes
        clinical_context_required=True
    ),

    # Phase 5: Temporal Analysis
    PassOrderEntry(
        pass_number=9,
        pass_name="Timeline Analysis",
        phase=ExecutionPhase.TEMPORAL_ANALYSIS,
        parallel_group=5,
        dependencies=[1, 8]
    ),
    PassOrderEntry(
        pass_number=10,
        pass_name="Contextual Insights",
        phase=ExecutionPhase.TEMPORAL_ANALYSIS,
        parallel_group=5,
        dependencies=[1, 2, 9]
    ),

    # Phase 6: Person-Centric Analysis
    PassOrderEntry(
        pass_number=11,
        pass_name="Person Identification",
        phase=ExecutionPhase.PERSON_CENTRIC,
        parallel_group=None,
        dependencies=[1]
    ),
    PassOrderEntry(
        pass_number=12,
        pass_name="Interaction Mapping",
        phase=ExecutionPhase.PERSON_CENTRIC,
        parallel_group=None,
        dependencies=[1, 11]
    ),
    PassOrderEntry(
        pass_number=13,
        pass_name="Gaslighting Detection",
        phase=ExecutionPhase.PERSON_CENTRIC,
        parallel_group=None,
        dependencies=[1, 5, 11],
        clinical_context_required=True
    ),
    PassOrderEntry(
        pass_number=14,
        pass_name="Relationship Analysis",
        phase=ExecutionPhase.PERSON_CENTRIC,
        parallel_group=None,
        dependencies=[1, 11, 12]
    ),
    PassOrderEntry(
        pass_number=15,
        pass_name="Intervention Recommendations",
        phase=ExecutionPhase.PERSON_CENTRIC,
        parallel_group=None,
        dependencies=[8, 11, 13, 14, 21, 22, 23, 24, 25],  # Now includes clinical context
        clinical_context_required=True
    ),

    # Phase 7: Advanced Analysis
    PassOrderEntry(
        pass_number=16,
        pass_name="Language Pattern Analysis",
        phase=ExecutionPhase.ADVANCED_ANALYSIS,
        parallel_group=6,
        dependencies=[1, 2, 11]
    ),
    PassOrderEntry(
        pass_number=17,
        pass_name="Cross-Validation",
        phase=ExecutionPhase.ADVANCED_ANALYSIS,
        parallel_group=None,
        dependencies=[4, 5, 6, 8, 13]
    ),
    PassOrderEntry(
        pass_number=18,
        pass_name="Pattern Correlation",
        phase=ExecutionPhase.ADVANCED_ANALYSIS,
        parallel_group=None,
        dependencies=[3, 4, 5, 9]
    ),
    PassOrderEntry(
        pass_number=19,
        pass_name="Anomaly Detection",
        phase=ExecutionPhase.ADVANCED_ANALYSIS,
        parallel_group=None,
        dependencies=[1, 2, 9]
    ),
    PassOrderEntry(
        pass_number=20,
        pass_name="Final Confidence Assessment",
        phase=ExecutionPhase.ADVANCED_ANALYSIS,
        parallel_group=None,
        dependencies=[8, 15, 17, 18, 19, 21, 22, 23, 24, 25]
    ),

    # Phase 8: Advanced Linguistic (passes 26-35)
    PassOrderEntry(
        pass_number=26,
        pass_name="Conflict Resolution Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=7,
        dependencies=[1, 2, 5]
    ),
    PassOrderEntry(
        pass_number=27,
        pass_name="Topic Modeling Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=7,
        dependencies=[1]
    ),
    PassOrderEntry(
        pass_number=28,
        pass_name="Cultural Context Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=7,
        dependencies=[1]
    ),
    PassOrderEntry(
        pass_number=29,
        pass_name="Temporal Pattern Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=8,
        dependencies=[1, 9]
    ),
    PassOrderEntry(
        pass_number=30,
        pass_name="Politeness/Formality Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=8,
        dependencies=[1, 2]
    ),
    PassOrderEntry(
        pass_number=31,
        pass_name="Power Dynamics Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=8,
        dependencies=[1, 5, 11]
    ),
    PassOrderEntry(
        pass_number=32,
        pass_name="Linguistic Complexity Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=9,
        dependencies=[1]
    ),
    PassOrderEntry(
        pass_number=33,
        pass_name="Linguistic Mirroring Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=9,
        dependencies=[1, 11]
    ),
    PassOrderEntry(
        pass_number=34,
        pass_name="Reciprocity Balance Analysis",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=9,
        dependencies=[1, 11, 12]
    ),
    PassOrderEntry(
        pass_number=35,
        pass_name="Advanced Cross-Linguistic Validation",
        phase=ExecutionPhase.ADVANCED_LINGUISTIC,
        parallel_group=None,
        dependencies=[26, 27, 28, 29, 30, 31, 32, 33, 34]
    ),
]


class PassOrderManager:
    """
    Manages optimized pass execution order.

    Key optimization: Clinical psychology passes (21-25) now run BEFORE
    behavioral detection passes (4-6), ensuring clinical context is
    available for behavioral risk assessment.
    """

    def __init__(self):
        """Initialize pass order manager"""
        self._pass_order = {p.pass_number: p for p in OPTIMIZED_PASS_ORDER}
        self._execution_sequence = self._build_execution_sequence()

    def _build_execution_sequence(self) -> List[int]:
        """
        Build execution sequence respecting dependencies.

        Returns:
            List of pass numbers in execution order
        """
        # Sort by phase first, then by pass number within phase
        sorted_passes = sorted(
            OPTIMIZED_PASS_ORDER,
            key=lambda p: (p.phase.value, p.pass_number)
        )
        return [p.pass_number for p in sorted_passes]

    def get_execution_order(self) -> List[int]:
        """Get optimized pass execution order"""
        return self._execution_sequence.copy()

    def get_pass_info(self, pass_number: int) -> Optional[PassOrderEntry]:
        """Get pass ordering information"""
        return self._pass_order.get(pass_number)

    def get_parallel_group(self, pass_number: int) -> Optional[int]:
        """Get parallel execution group for a pass"""
        entry = self._pass_order.get(pass_number)
        return entry.parallel_group if entry else None

    def get_dependencies(self, pass_number: int) -> List[int]:
        """Get dependencies for a pass"""
        entry = self._pass_order.get(pass_number)
        return entry.dependencies if entry else []

    def get_passes_by_phase(self, phase: ExecutionPhase) -> List[PassOrderEntry]:
        """Get all passes in a specific phase"""
        return [p for p in OPTIMIZED_PASS_ORDER if p.phase == phase]

    def get_clinical_context_passes(self) -> List[int]:
        """Get passes that provide clinical context"""
        return [p.pass_number for p in OPTIMIZED_PASS_ORDER if p.provides_clinical_context]

    def get_passes_requiring_clinical_context(self) -> List[int]:
        """Get passes that benefit from clinical context"""
        return [p.pass_number for p in OPTIMIZED_PASS_ORDER if p.clinical_context_required]

    def validate_order(self) -> Tuple[bool, List[str]]:
        """
        Validate that pass order respects all dependencies.

        Returns:
            Tuple of (is_valid, list of error messages)
        """
        errors = []
        execution_order = self.get_execution_order()
        executed = set()

        for pass_num in execution_order:
            entry = self._pass_order.get(pass_num)
            if not entry:
                errors.append(f"Pass {pass_num} not found in order configuration")
                continue

            # Check dependencies are already executed
            for dep in entry.dependencies:
                if dep not in executed:
                    errors.append(
                        f"Pass {pass_num} ({entry.pass_name}) depends on "
                        f"pass {dep} which has not been executed"
                    )

            executed.add(pass_num)

        return len(errors) == 0, errors

    def get_order_documentation(self) -> str:
        """Generate documentation for the pass order"""
        doc_lines = [
            "OPTIMIZED PASS EXECUTION ORDER",
            "=" * 50,
            "",
            "Key optimization: Clinical psychology passes (21-25) now run",
            "BEFORE behavioral detection passes (4-6), ensuring clinical",
            "context is available to inform behavioral risk assessments.",
            "",
        ]

        current_phase = None
        for pass_num in self.get_execution_order():
            entry = self._pass_order.get(pass_num)
            if not entry:
                continue

            if entry.phase != current_phase:
                current_phase = entry.phase
                doc_lines.append("")
                doc_lines.append(f"Phase {current_phase.value}: {current_phase.name}")
                doc_lines.append("-" * 40)

            flags = []
            if entry.provides_clinical_context:
                flags.append("[provides clinical context]")
            if entry.clinical_context_required:
                flags.append("[uses clinical context]")
            if entry.parallel_group:
                flags.append(f"[parallel:{entry.parallel_group}]")

            flag_str = " ".join(flags)
            doc_lines.append(f"  {entry.pass_number:2d}. {entry.pass_name:40s} {flag_str}")

        return "\n".join(doc_lines)


# Global instance
_pass_order_manager = PassOrderManager()


def get_pass_order_manager() -> PassOrderManager:
    """Get global pass order manager instance"""
    return _pass_order_manager


def get_optimized_execution_order() -> List[int]:
    """Get optimized pass execution order"""
    return _pass_order_manager.get_execution_order()


def validate_pass_order() -> Tuple[bool, List[str]]:
    """Validate pass order configuration"""
    return _pass_order_manager.validate_order()


# Log validation on module load
is_valid, errors = validate_pass_order()
if is_valid:
    logger.info("Pass ordering validated successfully - clinical passes precede behavioral")
else:
    for error in errors:
        logger.error(f"Pass order validation error: {error}")
