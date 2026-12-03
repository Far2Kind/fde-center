// Crawls the FDE source registry (RSS/Atom) and returns recent items plus per-source status.
const SOURCES = __SOURCES__;
const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36';
const DAYS = 21;
const PER_SOURCE = 8;
const cutoff = Date.now() - DAYS * 864e5;
const ent = (s) => String(s || '').replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').replace(/<[^>]+>/g, ' ')
  .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&nbsp;/g, ' ').replace(/&#(\d+);/g, (m, n) => String.fromCharCode(+n)).replace(/&amp;/g, '&')
  .replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const tag = (chunk, names) => { for (const n of names) { const m = chunk.match(new RegExp('<' + n + '(?:\\s[^>]*)?>([\\s\\S]*?)</' + n + '>', 'i')); if (m) return m[1]; } return ''; };
const linkOf = (chunk) => {
  const alt = chunk.match(/<link[^>]*rel=["']alternate["'][^>]*href=["']([^"']+)["']/i) || chunk.match(/<link[^>]*href=["']([^"']+)["'][^>]*rel=["']alternate["']/i);
  if (alt) return alt[1];
  const rss = chunk.match(/<link>([\s\S]*?)<\/link>/i);
  if (rss) return ent(rss[1]);
  const any = chunk.match(/<link[^>]*href=["']([^"']+)["']/i);
  return any ? any[1] : '';
};
const items = [];
const status = [];
for (let i = 0; i < SOURCES.length; i += 10) {
  const batch = SOURCES.slice(i, i + 10);
  const res = await Promise.all(batch.map(async (s) => {
    try {
      const xml = String(await this.helpers.httpRequest({ url: s.url, headers: { 'User-Agent': UA, Accept: 'application/rss+xml, application/atom+xml, application/xml, text/xml, */*' }, json: false, timeout: 25000 }));
      const chunks = xml.split(/<item[\s>]|<entry[\s>]/i).slice(1);
      const got = [];
      for (const c of chunks) {
        const title = ent(tag(c, ['title'])).slice(0, 240);
        const url = linkOf(c).trim();
        const d = new Date(ent(tag(c, ['pubDate', 'published', 'updated', 'dc:date']))).getTime();
        if (!title || !url || !d || d < cutoff || d > Date.now() + 2 * 864e5) continue;
        const summary = ent(tag(c, ['description', 'summary', 'content:encoded', 'content'])).slice(0, 700);
        got.push({ title, url, date: new Date(d).toISOString().slice(0, 10), source: s.name, category: s.category, lang: s.lang, home: s.home || '', snippet: summary });
        if (got.length >= PER_SOURCE) break;
      }
      return { s, got, ok: chunks.length > 0 };
    } catch (e) { return { s, got: [], ok: false, error: String(e.message || e).slice(0, 100) }; }
  }));
  res.forEach((r) => { items.push(...r.got); status.push({ name: r.s.name, url: r.s.url, category: r.s.category, lang: r.s.lang, ok: r.ok, recent: r.got.length, error: r.error || '' }); });
}
return [{ json: { items, status, crawled: items.length, sourcesOk: status.filter((x) => x.ok).length, sourcesTotal: SOURCES.length } }];
