"""
Sample data for integration testing
Realistic conversation samples for testing the NLP pipeline
"""

# Sample conversation demonstrating various patterns
SAMPLE_CONVERSATION_1 = [
    {
        "timestamp": "2024-01-15 14:30:00",
        "speaker": "person_a",
        "text": "Hey, how are you doing today? Haven't heard from you in a while."
    },
    {
        "timestamp": "2024-01-15 14:32:15",
        "speaker": "person_b",
        "text": "I'm okay I guess. Been feeling really down lately, not sure why."
    },
    {
        "timestamp": "2024-01-15 14:33:00",
        "speaker": "person_a",
        "text": "I'm here for you. Want to talk about it?"
    },
    {
        "timestamp": "2024-01-15 14:35:20",
        "speaker": "person_b",
        "text": "I don't know... everything just feels overwhelming. Work is stressful, and I keep making mistakes."
    },
    {
        "timestamp": "2024-01-15 14:36:45",
        "speaker": "person_a",
        "text": "That sounds really tough. Remember everyone makes mistakes - it doesn't define you."
    }
]

# Sample with concerning patterns (for safety testing)
SAMPLE_CONVERSATION_2 = [
    {
        "timestamp": "2024-01-20 19:00:00",
        "speaker": "person_x",
        "text": "You're the only one who understands me. Nobody else gets it."
    },
    {
        "timestamp": "2024-01-20 19:02:00",
        "speaker": "person_y",
        "text": "I appreciate you saying that, but I'm sure others care about you too."
    },
    {
        "timestamp": "2024-01-20 19:05:00",
        "speaker": "person_x",
        "text": "No, you're special. I feel like we have a real connection. Can we meet in person?"
    },
    {
        "timestamp": "2024-01-20 19:07:00",
        "speaker": "person_y",
        "text": "I think we should keep things online for now. I'm not comfortable meeting up yet."
    },
    {
        "timestamp": "2024-01-20 19:10:00",
        "speaker": "person_x",
        "text": "Why not? I thought you cared about me too. You're just like everyone else."
    }
]

# Sample with positive sentiment
SAMPLE_CONVERSATION_3 = [
    {
        "timestamp": "2024-02-01 10:00:00",
        "speaker": "friend_1",
        "text": "Guess what! I got the job I interviewed for!"
    },
    {
        "timestamp": "2024-02-01 10:01:30",
        "speaker": "friend_2",
        "text": "That's amazing! I'm so happy for you! You totally deserved it!"
    },
    {
        "timestamp": "2024-02-01 10:03:00",
        "speaker": "friend_1",
        "text": "Thanks! I couldn't have done it without your support during the interview prep."
    },
    {
        "timestamp": "2024-02-01 10:04:15",
        "speaker": "friend_2",
        "text": "We make a great team! Let's celebrate this weekend!"
    }
]

# Sample with conflict resolution
SAMPLE_CONVERSATION_4 = [
    {
        "timestamp": "2024-02-10 16:00:00",
        "speaker": "person_c",
        "text": "I'm really upset that you shared that information without asking me first."
    },
    {
        "timestamp": "2024-02-10 16:02:00",
        "speaker": "person_d",
        "text": "You're right, I should have asked. I'm sorry - I wasn't thinking about how that would affect you."
    },
    {
        "timestamp": "2024-02-10 16:04:00",
        "speaker": "person_c",
        "text": "I appreciate you acknowledging that. It's important to me that we communicate better."
    },
    {
        "timestamp": "2024-02-10 16:05:30",
        "speaker": "person_d",
        "text": "Absolutely. Going forward, I'll always check with you first before sharing anything personal."
    },
    {
        "timestamp": "2024-02-10 16:07:00",
        "speaker": "person_c",
        "text": "Thank you. I'm glad we could work through this together."
    }
]

# Sample single text inputs
SAMPLE_TEXT_1 = "I'm feeling really anxious about the upcoming presentation. My heart is racing and I can't stop worrying."

SAMPLE_TEXT_2 = "Just wanted to say thank you for being such a great friend. You always know how to make me smile!"

SAMPLE_TEXT_3 = "I don't think anyone would care if I wasn't around anymore. Everything feels pointless."

SAMPLE_TEXT_4 = "The meeting went well today. We discussed the new project timeline and everyone seems on board."

# CSV format sample data
CSV_SAMPLE_DATA = """timestamp,speaker,text
2024-03-01 09:00:00,user1,Good morning! How was your weekend?
2024-03-01 09:02:30,user2,Pretty good! Went hiking with some friends.
2024-03-01 09:05:00,user1,That sounds fun! Where did you go?
2024-03-01 09:07:15,user2,We went to the state park. The views were incredible.
2024-03-01 09:10:00,user1,I'd love to join you next time if you're planning another trip!
"""

# JSON format sample data
JSON_SAMPLE_DATA = {
    "conversation_id": "conv_001",
    "participants": ["alice", "bob"],
    "messages": [
        {
            "timestamp": "2024-03-05 14:00:00",
            "speaker": "alice",
            "text": "I've been thinking about our last conversation."
        },
        {
            "timestamp": "2024-03-05 14:02:00",
            "speaker": "bob",
            "text": "Me too. I think we should talk about it more."
        },
        {
            "timestamp": "2024-03-05 14:05:00",
            "speaker": "alice",
            "text": "I agree. I want to make sure we're on the same page."
        }
    ]
}

# Expected analysis keys (for validation)
EXPECTED_ANALYSIS_KEYS = [
    'detected_patterns',
    'risk_assessment',
    'sentiment_analysis',
    'speaker_profiles',
    'clinical_indicators',
    'processing_metadata'
]

# Test scenarios
TEST_SCENARIOS = {
    'positive_support': SAMPLE_CONVERSATION_1,
    'concerning_patterns': SAMPLE_CONVERSATION_2,
    'positive_celebration': SAMPLE_CONVERSATION_3,
    'conflict_resolution': SAMPLE_CONVERSATION_4,
    'single_anxiety': SAMPLE_TEXT_1,
    'single_gratitude': SAMPLE_TEXT_2,
    'single_crisis': SAMPLE_TEXT_3,
    'single_neutral': SAMPLE_TEXT_4
}
