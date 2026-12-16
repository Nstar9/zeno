import { useEffect } from 'react';

const SITE = 'https://zeno.example.com';
const DEFAULT_IMAGE = `${SITE}/og-image.png`;

/**
 * Client-side SEO head updater for SPA routes.
 * Googlebot executes JS; this keeps title/description/canonical in sync per page.
 */
export default function SeoHead({
  title,
  description,
  path = '/',
  image = DEFAULT_IMAGE,
  type = 'website',
  noIndex = false,
  jsonLd = null,
}) {
  useEffect(() => {
    const fullTitle = title;
    const url = `${SITE}${path.startsWith('/') ? path : `/${path}`}`;

    document.title = fullTitle;

    const setMeta = (attr, key, content) => {
      if (!content) return;
      let el = document.querySelector(`meta[${attr}="${key}"]`);
      if (!el) {
        el = document.createElement('meta');
        el.setAttribute(attr, key);
        document.head.appendChild(el);
      }
      el.setAttribute('content', content);
    };

    setMeta('name', 'title', fullTitle);
    setMeta('name', 'description', description);
    setMeta('name', 'robots', noIndex ? 'noindex, nofollow' : 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1');

    setMeta('property', 'og:type', type);
    setMeta('property', 'og:url', url);
    setMeta('property', 'og:title', fullTitle);
    setMeta('property', 'og:description', description);
    setMeta('property', 'og:image', image);
    setMeta('property', 'og:site_name', 'Zeno');

    setMeta('name', 'twitter:card', 'summary_large_image');
    setMeta('name', 'twitter:url', url);
    setMeta('name', 'twitter:title', fullTitle);
    setMeta('name', 'twitter:description', description);
    setMeta('name', 'twitter:image', image);

    let canonical = document.querySelector('link[rel="canonical"]');
    if (!canonical) {
      canonical = document.createElement('link');
      canonical.setAttribute('rel', 'canonical');
      document.head.appendChild(canonical);
    }
    canonical.setAttribute('href', url);

    const scriptId = 'zeno-page-jsonld';
    let script = document.getElementById(scriptId);
    if (jsonLd) {
      if (!script) {
        script = document.createElement('script');
        script.id = scriptId;
        script.type = 'application/ld+json';
        document.head.appendChild(script);
      }
      script.textContent = JSON.stringify(jsonLd);
    } else if (script) {
      script.remove();
    }

    return () => {
      const pageScript = document.getElementById(scriptId);
      if (pageScript) pageScript.remove();
    };
  }, [title, description, path, image, type, noIndex, jsonLd]);

  return null;
}
