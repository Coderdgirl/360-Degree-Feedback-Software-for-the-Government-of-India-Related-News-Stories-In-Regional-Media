"""
Test script for multilingual sentiment analysis
Demonstrates MuRIL vs XLM-RoBERTa performance on Indian languages
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from language_processor import MultilingualProcessor
from nlp_model import NLPModel


def test_language_detection():
    """Test language detection on various Indian languages."""
    print("=" * 80)
    print("LANGUAGE DETECTION TESTS")
    print("=" * 80)
    
    processor = MultilingualProcessor()
    
    test_cases = [
        ("यह एक अच्छी खबर है", "Hindi"),
        ("இது ஒரு நல்ல செய்தி", "Tamil"),
        ("ಇದು ಒಂದು ಒಳ್ಳೆಯ ಸುದ್ದಿ", "Kannada"),
        ("ఇది మంచి వార్త", "Telugu"),
        ("এটি একটি ভাল খবর", "Bengali"),
        ("આ એક સારા સમાચાર છે", "Gujarati"),
        ("हे एक चांगली बातमी आहे", "Marathi"),
        ("ਇਹ ਇੱਕ ਚੰਗੀ ਖ਼ਬਰ ਹੈ", "Punjabi"),
        ("ഇത് ഒരു നല്ല വാർത്തയാണ്", "Malayalam"),
        ("ଏହା ଏକ ଭଲ ଖବର", "Odia"),
        ("This is good news", "English"),
    ]
    
    for text, expected_lang in test_cases:
        result = processor.detect_language(text)
        print(f"\nText: {text}")
        print(f"Expected: {expected_lang}")
        print(f"Detected: {result['name']} ({result['code']})")
        print(f"Script: {result['script']}")
        print(f"Confidence: {result['confidence']:.2f}")
        print("-" * 80)


def test_sentiment_analysis():
    """Test sentiment analysis with MuRIL vs XLM-RoBERTa."""
    print("\n" + "=" * 80)
    print("SENTIMENT ANALYSIS TESTS (MuRIL vs XLM-RoBERTa)")
    print("=" * 80)
    
    nlp = NLPModel()
    processor = MultilingualProcessor()
    
    test_cases = [
        # Hindi - Positive
        ("यह सरकार की एक बहुत अच्छी योजना है जो गरीबों की मदद करेगी", "hi", "Positive"),
        # Hindi - Negative
        ("यह एक बहुत बुरा निर्णय है जो लोगों को नुकसान पहुंचाएगा", "hi", "Negative"),
        # Tamil - Positive
        ("இது மக்களுக்கு உதவும் ஒரு சிறந்த திட்டம்", "ta", "Positive"),
        # Kannada - Negative
        ("ಇದು ಒಂದು ಕೆಟ್ಟ ನಿರ್ಧಾರ", "kn", "Negative"),
        # English - Positive
        ("This is an excellent government initiative for farmers", "en", "Positive"),
    ]
    
    for text, lang_code, expected_sentiment in test_cases:
        # Detect language
        lang_result = processor.detect_language(text)
        detected_lang = lang_result['code']
        
        # Analyze with language-aware sentiment
        result = nlp.analyze(text, language=detected_lang)
        sentiment = result.get('sentiment', {})
        
        print(f"\nText: {text}")
        print(f"Language: {lang_result['name']} ({detected_lang})")
        print(f"Expected Sentiment: {expected_sentiment}")
        print(f"Detected Sentiment: {sentiment.get('label', 'N/A')}")
        print(f"Confidence: {sentiment.get('score', 0):.4f}")
        print(f"Model Used: {'MuRIL' if detected_lang in ['hi', 'kn', 'ta', 'te', 'bn', 'gu', 'mr', 'pa', 'ml', 'or', 'ur'] else 'XLM-RoBERTa'}")
        print("-" * 80)


def test_translation():
    """Test IndicTrans2 translation."""
    print("\n" + "=" * 80)
    print("TRANSLATION TESTS (IndicTrans2)")
    print("=" * 80)
    
    processor = MultilingualProcessor()
    
    test_cases = [
        ("प्रधानमंत्री ने नई योजना की घोषणा की", "hi"),
        ("முதலமைச்சர் புதிய திட்டத்தை அறிவித்தார்", "ta"),
        ("ಮುಖ್ಯಮಂತ್ರಿ ಹೊಸ ಯೋಜನೆಯನ್ನು ಘೋಷಿಸಿದರು", "kn"),
    ]
    
    for text, lang_code in test_cases:
        lang_result = processor.detect_language(text)
        print(f"\nOriginal ({lang_result['name']}): {text}")
        
        translated = processor.translate_to_english(text, lang_code)
        if translated:
            print(f"Translated (English): {translated}")
        else:
            print("Translation: Not available (model not loaded)")
        print("-" * 80)


if __name__ == "__main__":
    print("\n" + "🇮🇳" * 20)
    print("NEWSSCOPE INDIA - MULTILINGUAL NLP TESTING")
    print("🇮🇳" * 20 + "\n")
    
    # Test language detection
    test_language_detection()
    
    # Test sentiment analysis
    test_sentiment_analysis()
    
    # Test translation
    test_translation()
    
    print("\n" + "=" * 80)
    print("TESTS COMPLETED")
    print("=" * 80)
