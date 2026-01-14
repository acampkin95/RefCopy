#!/usr/bin/env python3
"""
Pass Registry

Manages pass registration, execution order, and dependency resolution.
"""

import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

from .base_pass import BasePass, PassResult, PassGroup

logger = logging.getLogger(__name__)


@dataclass
class PassMetadata:
    """Metadata about a registered pass"""
    pass_instance: BasePass
    pass_number: int
    pass_name: str
    pass_group: PassGroup
    dependencies: List[str] = field(default_factory=list)
    parallel_group: Optional[int] = None  # Passes with same parallel_group can run in parallel


class PassRegistry:
    """
    Registry for managing pipeline passes.

    Handles:
    - Pass registration
    - Execution order
    - Dependency resolution
    - Parallel execution groups
    """

    def __init__(self):
        """Initialize empty registry"""
        self._passes: Dict[int, PassMetadata] = {}
        self._pass_by_name: Dict[str, PassMetadata] = {}
        self._parallel_groups: Dict[int, List[PassMetadata]] = {}

    def register(
        self,
        pass_instance: BasePass,
        parallel_group: Optional[int] = None
    ) -> None:
        """
        Register a pass in the registry.

        Args:
            pass_instance: The pass instance to register
            parallel_group: Optional parallel group ID for concurrent execution
        """
        metadata = PassMetadata(
            pass_instance=pass_instance,
            pass_number=pass_instance.pass_number,
            pass_name=pass_instance.pass_name,
            pass_group=pass_instance.pass_group,
            dependencies=pass_instance.dependencies,
            parallel_group=parallel_group
        )

        self._passes[pass_instance.pass_number] = metadata
        self._pass_by_name[pass_instance.pass_name] = metadata

        # Track parallel groups
        if parallel_group is not None:
            if parallel_group not in self._parallel_groups:
                self._parallel_groups[parallel_group] = []
            self._parallel_groups[parallel_group].append(metadata)

        logger.debug(f"Registered {pass_instance}")

    def get_pass(self, pass_number: int) -> Optional[BasePass]:
        """Get pass by number"""
        metadata = self._passes.get(pass_number)
        return metadata.pass_instance if metadata else None

    def get_pass_by_name(self, pass_name: str) -> Optional[BasePass]:
        """Get pass by name"""
        metadata = self._pass_by_name.get(pass_name)
        return metadata.pass_instance if metadata else None

    def get_execution_order(self) -> List[int]:
        """
        Get pass numbers in execution order.

        Returns:
            List of pass numbers sorted by execution order
        """
        return sorted(self._passes.keys())

    def get_parallel_groups(self) -> Dict[int, List[PassMetadata]]:
        """
        Get passes grouped by parallel execution group.

        Returns:
            Dict mapping parallel group ID to list of passes
        """
        return self._parallel_groups.copy()

    def validate_dependencies(self) -> bool:
        """
        Validate that all pass dependencies are met.

        Returns:
            bool: True if all dependencies are valid
        """
        all_pass_names = set(self._pass_by_name.keys())

        for metadata in self._passes.values():
            for dep in metadata.dependencies:
                if dep not in all_pass_names:
                    logger.error(f"Pass '{metadata.pass_name}' depends on unknown pass '{dep}'")
                    return False

                # Check that dependency comes before this pass
                dep_metadata = self._pass_by_name[dep]
                if dep_metadata.pass_number >= metadata.pass_number:
                    logger.error(
                        f"Pass '{metadata.pass_name}' (#{metadata.pass_number}) "
                        f"depends on '{dep}' (#{dep_metadata.pass_number}) which comes after it"
                    )
                    return False

        logger.info("All pass dependencies validated successfully")
        return True

    def get_passes_by_group(self, group: PassGroup) -> List[PassMetadata]:
        """
        Get all passes in a specific group.

        Args:
            group: The PassGroup to filter by

        Returns:
            List of PassMetadata for passes in the group
        """
        return [
            metadata for metadata in self._passes.values()
            if metadata.pass_group == group
        ]

    def execute_all(self, **kwargs) -> Dict[int, PassResult]:
        """
        Execute all registered passes in order with parallel group optimization.

        Args:
            **kwargs: Arguments to pass to each pass

        Returns:
            Dict mapping pass number to PassResult
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import time

        results: Dict[int, PassResult] = {}
        available_results: Dict[str, Any] = {}
        parallel_groups = self.get_parallel_groups()

        # Execute sequential passes first
        sequential_passes = [p for p in self._passes.values() if p.parallel_group is None]
        
        for metadata in sequential_passes:
            pass_instance = metadata.pass_instance
            pass_num = metadata.pass_number

            logger.info(f"\n[PASS {pass_num}] {metadata.pass_name}")
            logger.info("-" * 70)

            # Validate dependencies
            if not pass_instance.validate_dependencies(available_results):
                logger.warning(f"Skipping {metadata.pass_name} due to missing dependencies")
                results[pass_num] = PassResult(
                    pass_number=pass_num,
                    pass_name=metadata.pass_name,
                    data={},
                    success=False,
                    error="Missing dependencies"
                )
                continue

            # Execute pass
            start_time = time.time()
            result = pass_instance.execute(**kwargs)
            execution_time = time.time() - start_time
            
            logger.info(f"Pass {pass_num} completed in {execution_time:.2f}s")
            results[pass_num] = result

            # Make result available for dependent passes
            available_results[pass_instance.cache_key] = result.data

        # Execute parallel groups
        for group_id, passes in sorted(parallel_groups.items()):
            logger.info(f"\n[PARALLEL GROUP {group_id}] Executing {len(passes)} passes")
            logger.info("-" * 70)

            group_start_time = time.time()
            
            # Check dependencies for all passes in group
            ready_passes = []
            for metadata in passes:
                if metadata.pass_instance.validate_dependencies(available_results):
                    ready_passes.append(metadata)
                else:
                    logger.warning(f"Skipping {metadata.pass_name} due to missing dependencies")
                    results[metadata.pass_number] = PassResult(
                        pass_number=metadata.pass_number,
                        pass_name=metadata.pass_name,
                        data={},
                        success=False,
                        error="Missing dependencies"
                    )

            if len(ready_passes) == 1:
                # Single pass - execute directly
                metadata = ready_passes[0]
                result = metadata.pass_instance.execute(**kwargs)
                results[metadata.pass_number] = result
                available_results[metadata.pass_instance.cache_key] = result.data
            else:
                # Execute passes in parallel
                with ThreadPoolExecutor(max_workers=len(ready_passes)) as executor:
                    future_to_pass = {
                        executor.submit(p.pass_instance.execute, **kwargs): p 
                        for p in ready_passes
                    }
                    
                    for future in as_completed(future_to_pass):
                        metadata = future_to_pass[future]
                        try:
                            result = future.result()
                            results[metadata.pass_number] = result
                            available_results[metadata.pass_instance.cache_key] = result.data
                        except Exception as e:
                            logger.error(f"Parallel pass {metadata.pass_name} failed: {e}")
                            results[metadata.pass_number] = PassResult(
                                pass_number=metadata.pass_number,
                                pass_name=metadata.pass_name,
                                data={},
                                success=False,
                                error=str(e)
                            )

            group_time = time.time() - group_start_time
            logger.info(f"Parallel group {group_id} completed in {group_time:.2f}s")

        return results

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get registry statistics.

        Returns:
            Dict with statistics about registered passes
        """
        group_counts = {}
        for group in PassGroup:
            group_counts[group.value] = len(self.get_passes_by_group(group))

        return {
            'total_passes': len(self._passes),
            'passes_by_group': group_counts,
            'parallel_groups': len(self._parallel_groups),
            'passes_with_dependencies': sum(
                1 for m in self._passes.values() if m.dependencies
            )
        }

    def __len__(self) -> int:
        """Get number of registered passes"""
        return len(self._passes)

    def __repr__(self) -> str:
        return f"<PassRegistry passes={len(self._passes)} groups={len(self._parallel_groups)}>"
