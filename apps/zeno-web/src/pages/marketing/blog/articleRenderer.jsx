import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

/** Render structured article blocks from the scheduled content registry. */
export function ArticleBody({ blocks }) {
  return blocks.map((block, i) => {
    switch (block.t) {
      case 'h1':
        return <H1 key={i}>{block.c}</H1>;
      case 'lead':
        return <Lead key={i}>{block.c}</Lead>;
      case 'h2':
        return <H2 key={i}>{block.c}</H2>;
      case 'p':
        return <P key={i}>{block.c}</P>;
      case 'pLink':
        return (
          <P key={i}>
            {block.before}
            <Link to={block.link} style={{ color: accent, fontWeight: 600 }}>{block.linkText}</Link>
            {block.after}
          </P>
        );
      case 'ul':
        return <Ul key={i} items={block.items} />;
      case 'related':
        return (
          <P key={i}>
            {block.links.map((l, j) => (
              <span key={l.to}>
                {j > 0 && ' · '}
                <Link to={l.to} style={{ color: accent, fontWeight: 600 }}>{l.label}</Link>
              </span>
            ))}
          </P>
        );
      default:
        return null;
    }
  });
}

export function RegistryArticle({ article }) {
  return (
    <ArticleShell
      eyebrow={article.eyebrow}
      title={article.title}
      description={article.description}
      path={`/blog/${article.slug}`}
      datePublished={article.datePublished}
    >
      <ArticleBody blocks={article.blocks} />
    </ArticleShell>
  );
}
