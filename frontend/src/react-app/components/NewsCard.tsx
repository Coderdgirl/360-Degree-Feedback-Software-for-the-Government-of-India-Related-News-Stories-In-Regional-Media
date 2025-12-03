import { Calendar, Globe, TrendingUp, TrendingDown, Minus, ExternalLink } from 'lucide-react';
import { NewsArticle } from '@/shared/types';
import ClassificationBadge from './ClassificationBadge';

interface NewsCardProps {
  article: NewsArticle;
}

const LANGUAGE_NAMES: { [key: string]: string } = {
  en: 'English',
  hi: 'Hindi',
  kn: 'Kannada',
  ta: 'Tamil',
  te: 'Telugu',
  bn: 'Bengali',
  gu: 'Gujarati',
  mr: 'Marathi',
  pa: 'Punjabi',
  ml: 'Malayalam',
  or: 'Odia',
  ur: 'Urdu',
};

const SCRIPT_FONTS: { [key: string]: string } = {
  'Devanagari': 'font-devanagari',
  'Tamil': 'font-tamil',
  'Telugu': 'font-telugu',
  'Kannada': 'font-kannada',
  'Bengali': 'font-bengali',
  'Gujarati': 'font-gujarati',
  'Malayalam': 'font-malayalam',
  'Odia': 'font-odia',
  'Gurmukhi': 'font-gurmukhi',
  'Arabic': 'font-urdu', // Urdu uses Arabic script
};

export default function NewsCard({ article }: NewsCardProps) {
  const hasTranslation = !!(article.translated_title || article.translated_summary);
  const isNonEnglish = article.detected_language && article.detected_language !== 'en';
  
  // Get script-specific font class for regional languages
  const getScriptFont = () => {
    if (article.detected_script && article.detected_script !== 'Latin') {
      return SCRIPT_FONTS[article.detected_script] || '';
    }
    return '';
  };
  
  const scriptFontClass = getScriptFont();
  const getSentimentIcon = (sentiment: string | null) => {
    switch (sentiment) {
      case 'positive':
        return <TrendingUp className="w-4 h-4 text-green-700" />;
      case 'negative':
        return <TrendingDown className="w-4 h-4 text-red-700" />;
      default:
        return <Minus className="w-4 h-4 text-blue-700" />;
    }
  };

  const getSentimentColor = (sentiment: string | null) => {
    switch (sentiment) {
      case 'positive':
        return 'text-green-700 bg-green-100 border-2 border-green-300';
      case 'negative':
        return 'text-red-700 bg-red-100 border-2 border-red-300';
      default:
        return 'text-blue-700 bg-blue-100 border-2 border-blue-300';
    }
  };

  const getCategoryColor = (category: string | null) => {
    const colors: { [key: string]: string } = {
      'Health': 'bg-blue-100 text-blue-800',
      'Education': 'bg-green-100 text-green-800',
      'Policy': 'bg-purple-100 text-purple-800',
      'Governance': 'bg-orange-100 text-orange-800',
      'Economy': 'bg-yellow-100 text-yellow-800',
      'Technology': 'bg-indigo-100 text-indigo-800',
      'Environment': 'bg-teal-100 text-teal-800',
    };
    return colors[category || ''] || 'bg-gray-100 text-gray-800';
  };

  const formatDate = (dateStr: string | null | undefined) => {
    if (!dateStr) return 'Unknown date';
    return new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const handleCardClick = () => {
    if (article.url && (article.url.startsWith('http://') || article.url.startsWith('https://'))) {
      window.open(article.url, '_blank,', 'noopener,noreferrer');
    }
  };

  return (
    <div 
      className={`bg-white dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 p-6 hover:shadow-lg transition-shadow ${
        article.url ? 'cursor-pointer' : ''
      }`}
      onClick={handleCardClick}
    >
      <div className="flex items-start justify-between mb-3">
        <div className="flex-1">
          {/* Original Regional Language Title */}
          {isNonEnglish && hasTranslation ? (
            <>
              <h3 className={`text-lg font-semibold text-gray-900 dark:text-white mb-1 line-clamp-2 ${scriptFontClass}`}>
                {article.title}
              </h3>
              <h4 className="text-base font-medium text-gray-600 dark:text-gray-400 mb-2 line-clamp-2 italic">
                {article.translated_title || 'Translation not available'}
              </h4>
            </>
          ) : (
            <h3 className={`text-lg font-semibold text-gray-900 dark:text-white mb-2 line-clamp-2 ${scriptFontClass}`}>
              {article.title}
            </h3>
          )}
          
          <div className="flex items-center flex-wrap gap-2 text-sm text-gray-500 dark:text-gray-400 mb-3">
            <div className="flex items-center space-x-1">
              <Calendar className="w-4 h-4" />
              <span>{formatDate(article.published_at)}</span>
            </div>
            
            {article.detected_language && (
              <div className="flex items-center space-x-1">
                <Globe className="w-4 h-4" />
                <span className="capitalize">
                  {LANGUAGE_NAMES[article.detected_language] || article.detected_language}
                </span>
                {article.detected_script && article.detected_script !== 'Latin' && (
                  <span className="text-xs text-gray-400 dark:text-gray-500">({article.detected_script})</span>
                )}
              </div>
            )}
            
            {article.region && (
              <span className="px-2 py-1 bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 rounded text-xs">
                {article.region}
              </span>
            )}
            
            {hasTranslation && isNonEnglish && (
              <div className="flex items-center space-x-1 px-2 py-1 bg-green-50 border border-green-200 text-green-700 rounded text-xs">
                <Globe className="w-3 h-3" />
                <span>Translated</span>
              </div>
            )}
          </div>
        </div>
        
        {article.url && (
          <div
            className="p-2 text-gray-400 hover:text-gray-600 transition-colors cursor-pointer"
            title="Read full article"
            onClick={(e) => e.stopPropagation()}
          >
            <ExternalLink className="w-4 h-4" />
          </div>
        )}
      </div>

      {/* Article Summary/Content */}
      {isNonEnglish && hasTranslation ? (
        <>
          <p className={`text-gray-700 dark:text-gray-300 mb-2 line-clamp-3 ${scriptFontClass}`}>
            {article.summary || (article.content ? article.content.substring(0, 200) + '...' : '')}
          </p>
          <p className="text-gray-600 dark:text-gray-400 mb-4 line-clamp-3 italic text-sm">
            {article.translated_summary || 'Translation not available'}
          </p>
        </>
      ) : (
        <p className={`text-gray-700 dark:text-gray-300 mb-4 line-clamp-3 ${scriptFontClass}`}>
          {article.summary || (article.content ? article.content.substring(0, 200) + '...' : '')}
        </p>
      )}

      <div className="flex items-center justify-between">
        <div className="flex items-center flex-wrap gap-2">
          {/* Content Classification Badge */}
          {article.content_category && (
            <ClassificationBadge
              category={article.content_category}
              subCategory={article.content_sub_category || undefined}
              confidence={article.classification_confidence || undefined}
              size="sm"
            />
          )}
          
          {article.topic_labels && article.topic_labels.length > 0 && (
            <span className={`px-2 py-1 rounded text-xs font-medium ${getCategoryColor(article.topic_labels[0])}`}>
              {article.topic_labels[0]}
            </span>
          )}
          
          {article.source && (
            <span className="px-2 py-1 bg-blue-50 text-blue-700 rounded text-xs">
              {article.source}
            </span>
          )}
        </div>

        {(() => {
          const sentiment = (article.sentiment_label || 'neutral').toLowerCase();
          return (
            <div className={`flex items-center space-x-1 px-2 py-1 rounded text-xs font-medium ${getSentimentColor(sentiment)}`}>
              {getSentimentIcon(sentiment)}
              <span className="capitalize">{sentiment}</span>
              {typeof article.sentiment_score === 'number' && (
                <span className="ml-1">({article.sentiment_score.toFixed(2)})</span>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );
}
