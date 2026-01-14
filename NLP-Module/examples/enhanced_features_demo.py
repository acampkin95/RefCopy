#!/usr/bin/env python3
"""
Enhanced NLP Module Integration Example

Demonstrates the refactored NLP Module with new features:
- Batch processing
- Real-time streaming
- Advanced caching
- Performance monitoring
- Text generation & summarization
"""

import asyncio
import logging
import time
from typing import List, Dict, Any

from nlp_module import NLPModule, ModuleConfig, ProcessingResult
from nlp_core.realtime_processor import create_realtime_processor, StreamEvent
from nlp_core.text_generation import create_summarizer, create_generator
from utils.advanced_cache_manager import create_cache_manager
from utils.performance_monitor import start_monitoring, stop_monitoring, get_global_monitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def demonstrate_enhanced_nlp_module():
    """Demonstrate all enhanced features of the NLP Module"""
    
    print("=" * 80)
    print("ENHANCED NLP MODULE DEMONSTRATION")
    print("=" * 80)
    
    # 1. Start performance monitoring
    print("\n1. Starting Performance Monitoring...")
    start_monitoring(interval=0.5)
    
    # 2. Create enhanced configuration
    print("\n2. Creating Enhanced Configuration...")
    config = ModuleConfig(
        enable_sentiment_analysis=True,
        enable_behavioral_analysis=True,
        enable_grooming_detection=True,
        enable_risk_assessment=True,
        enable_caching=True,
        include_confidence_scores=True,
        include_explanations=True,
        include_execution_metrics=True,
        max_cache_entries=1000,
        cache_ttl_seconds=3600
    )
    
    # 3. Initialize NLP Module with advanced cache
    print("\n3. Initializing NLP Module with Advanced Cache...")
    cache_manager = create_cache_manager(
        max_size_mb=50,
        max_entries=1000,
        default_ttl=3600
    )
    
    nlp = NLPModule(config=config)
    
    # 4. Demonstrate enhanced single processing
    print("\n4. Enhanced Single Text Processing...")
    test_text = "I am feeling concerned about the recent messages. Someone keeps asking me to keep secrets and buy me expensive gifts. This makes me uncomfortable, but they say it's normal and I should trust them completely."
    
    start_time = time.time()
    result = nlp.process(test_text, output_format='json')
    processing_time = time.time() - start_time
    
    print(f"Processing time: {processing_time:.3f}s")
    print(f"Result success: {result.get('success', False) if isinstance(result, dict) else 'Processed'}")
    
    # 5. Demonstrate batch processing
    print("\n5. Batch Processing Demonstration...")
    batch_texts = [
        "I had a wonderful day at the park with friends.",
        "This situation is making me feel anxious and worried.",
        "Can you help me understand what's happening here?",
        "I trust your judgment completely on this matter.",
        "The meeting went well and we accomplished our goals."
    ]
    
    start_time = time.time()
    batch_results = nlp.batch_process(
        batch_texts,
        parallel=True,
        show_progress=True
    )
    batch_time = time.time() - start_time
    
    print(f"Batch processing time: {batch_time:.3f}s for {len(batch_texts)} texts")
    print(f"Average time per text: {batch_time/len(batch_texts):.3f}s")
    print(f"Batch success rate: {sum(1 for r in batch_results if r.success) / len(batch_results):.1%}")
    
    # 6. Demonstrate text summarization
    print("\n6. Text Summarization Demonstration...")
    long_text = """
    The integration of artificial intelligence in healthcare systems has revolutionized patient care and diagnostic processes. 
    Machine learning algorithms can now detect patterns in medical imaging that might be missed by human observers. 
    Natural language processing helps in analyzing clinical notes and patient records to extract meaningful insights. 
    However, the implementation of these technologies faces challenges including data privacy concerns, 
    the need for extensive validation, and ensuring equitable access across different healthcare systems. 
    Despite these challenges, the potential benefits include improved diagnostic accuracy, personalized treatment plans, 
    and more efficient healthcare delivery. The future of AI in healthcare looks promising with ongoing research 
    in areas like drug discovery, robotic surgery, and predictive analytics for disease prevention.
    """
    
    summarizer = create_summarizer()
    summary_result = summarizer.summarize(
        long_text,
        method='hybrid',
        max_sentences=3
    )
    
    print(f"Original length: {summary_result.original_length} characters")
    print(f"Summary length: {summary_result.summary_length} characters")
    print(f"Compression ratio: {summary_result.compression_ratio:.1%}")
    print(f"Summary: {summary_result.summary}")
    
    # 7. Demonstrate text generation
    print("\n7. Text Generation Demonstration...")
    generator = create_generator()
    
    generation_result = generator.generate(
        prompt="The analysis reveals that",
        method='template',
        style='formal'
    )
    
    print(f"Generated text: {generation_result.generated_text}")
    print(f"Method: {generation_result.method}")
    print(f"Confidence: {generation_result.confidence:.1%}")
    
    # 8. Demonstrate real-time processing (simplified)
    print("\n8. Real-time Processing Demonstration...")
    asyncio.run(demonstrate_realtime_processing())
    
    # 9. Show performance report
    print("\n9. Performance Report...")
    monitor = get_global_monitor()
    performance_report = monitor.get_performance_report()
    
    print(f"Total function calls: {performance_report['summary']['total_function_calls']}")
    print(f"Total execution time: {performance_report['summary']['total_execution_time']:.3f}s")
    print(f"Error rate: {performance_report['summary']['error_rate']:.1%}")
    
    if performance_report['bottlenecks']:
        print("\nDetected Bottlenecks:")
        for bottleneck in performance_report['bottlenecks']:
            print(f"- {bottleneck['type']}: {bottleneck.get('recommendation', 'No recommendation')}")
    
    # 10. Cleanup
    print("\n10. Cleanup...")
    stop_monitoring()
    cache_manager.stop()
    
    print("\n" + "=" * 80)
    print("DEMONSTRATION COMPLETE")
    print("=" * 80)


async def demonstrate_realtime_processing():
    """Demonstrate real-time processing capabilities"""
    
    # Create real-time processor
    processor = create_realtime_processor(max_concurrent_sessions=10)
    
    # Test text for streaming
    test_text = "I need help understanding a complex situation that has been developing recently."
    
    print("Starting real-time processing...")
    
    # Process with streaming
    event_count = 0
    async for event in processor.process_stream(
        test_text,
        include_progress=True
    ):
        event_count += 1
        
        if event.event_type == 'start':
            print(f"  Started processing (Session: {event.session_id[:8]}...)")
        elif event.event_type == 'progress':
            progress = event.data.get('progress', 0) * 100
            step = event.data.get('description', 'Unknown step')
            print(f"  Progress: {progress:.0f}% - {step}")
        elif event.event_type == 'result':
            print(f"  Processing completed!")
        elif event.event_type == 'error':
            print(f"  Error: {event.data.get('error', 'Unknown error')}")
    
    print(f"Received {event_count} streaming events")
    
    # Show processor statistics
    stats = processor.get_statistics()
    print(f"Processor stats: {stats}")


def demonstrate_pipeline_optimization():
    """Demonstrate pipeline optimization features"""
    
    print("\n" + "=" * 60)
    print("PIPELINE OPTIMIZATION DEMONSTRATION")
    print("=" * 60)
    
    from pipeline.pass_factory import PassFactory
    from pipeline.pass_registry import PassRegistry
    
    # Create mock analyzers (simplified for demo)
    class MockAnalyzer:
        def analyze(self, text):
            return {"mock_result": True, "confidence": 0.8}
    
    # Create pass factory with mock analyzers
    factory = PassFactory(
        csv_validator=MockAnalyzer(),
        sentiment_analyzer=MockAnalyzer(),
        grooming_detector=MockAnalyzer(),
        manipulation_detector=MockAnalyzer(),
        deception_analyzer=MockAnalyzer(),
        intent_classifier=MockAnalyzer(),
        risk_scorer=MockAnalyzer(),
        person_analyzer=MockAnalyzer()
    )
    
    # Create registry with parallel execution
    registry = factory.create_registry(enabled_passes=[1, 2, 3, 4, 5, 6, 7, 8])
    
    print(f"Created registry with {len(registry)} passes")
    print(f"Parallel groups: {list(registry.get_parallel_groups().keys())}")
    
    # Get statistics
    stats = registry.get_statistics()
    print(f"Passes by group: {stats['passes_by_group']}")
    print(f"Parallel groups: {stats['parallel_groups']}")
    
    # Execute with timing
    test_messages = [{"text": "Test message for pipeline"}]
    
    start_time = time.time()
    results = registry.execute_all(messages=test_messages)
    execution_time = time.time() - start_time
    
    print(f"Pipeline execution time: {execution_time:.3f}s")
    print(f"Successful passes: {sum(1 for r in results.values() if r.success)}/{len(results)}")


def demonstrate_cache_performance():
    """Demonstrate advanced caching performance"""
    
    print("\n" + "=" * 60)
    print("ADVANCED CACHING DEMONSTRATION")
    print("=" * 60)
    
    # Create cache manager
    cache = create_cache_manager(
        max_size_mb=10,
        max_entries=100,
        default_ttl=60
    )
    
    # Test cache performance
    test_data = {
        "analysis_result": {
            "sentiment": {"score": 0.7, "label": "positive"},
            "risk": {"score": 0.3, "level": "low"},
            "patterns": ["pattern1", "pattern2"]
        }
    }
    
    # Cache some data
    print("Caching test data...")
    keys = [f"test_key_{i}" for i in range(50)]
    
    start_time = time.time()
    for key in keys:
        cache.put(key, test_data)
    cache_time = time.time() - start_time
    
    print(f"Cached {len(keys)} items in {cache_time:.3f}s")
    
    # Test cache retrieval
    print("Testing cache retrieval...")
    start_time = time.time()
    hits = 0
    for key in keys:
        if cache.get(key) is not None:
            hits += 1
    retrieve_time = time.time() - start_time
    
    print(f"Retrieved {hits}/{len(keys)} items in {retrieve_time:.3f}s")
    
    # Show cache statistics
    stats = cache.get_statistics()
    print(f"Cache statistics: {stats.to_dict()}")
    
    # Test eviction
    print("Testing cache eviction...")
    for i in range(100, 200):  # Add more items to trigger eviction
        cache.put(f"evict_test_{i}", {"data": f"test_{i}"})
    
    final_stats = cache.get_statistics()
    print(f"Final cache statistics: {final_stats.to_dict()}")
    print(f"Evictions: {final_stats.evictions}")
    
    cache.stop()


if __name__ == "__main__":
    """Main demonstration"""
    try:
        # Run main demonstration
        demonstrate_enhanced_nlp_module()
        
        # Run specific feature demonstrations
        demonstrate_pipeline_optimization()
        demonstrate_cache_performance()
        
        print("\n✅ All demonstrations completed successfully!")
        
    except Exception as e:
        logger.error(f"Demonstration failed: {e}", exc_info=True)
        print(f"\n❌ Demonstration failed: {e}")
    
    finally:
        # Ensure cleanup
        try:
            stop_monitoring()
        except:
            pass
