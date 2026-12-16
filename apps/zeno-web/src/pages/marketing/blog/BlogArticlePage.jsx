import { Navigate, useParams } from 'react-router-dom';
import { RegistryArticle } from './articleRenderer';
import { SCHEDULED_BY_SLUG, isPostPublished } from './scheduledArticles';

export default function BlogArticlePage() {
  const { slug } = useParams();
  const article = SCHEDULED_BY_SLUG[slug];

  if (!article || !isPostPublished(article.datePublished)) {
    return <Navigate to="/blog" replace />;
  }

  return <RegistryArticle article={article} />;
}
