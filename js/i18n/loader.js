// Load only the language pack this visitor needs, then data.js and app.js.
// index.html references this file; everything else is fetched with the same ?v=<build>.
(function () {
    'use strict';
    const LANGS = ['en', 'zh', 'zh-Hant', 'ja', 'ko', 'es', 'pt', 'fr', 'de', 'it', 'ru', 'ar', 'hi', 'id', 'tr', 'vi', 'th'];
    const self = document.currentScript;
    const build = self ? new URL(self.src, location.href).searchParams.get('v') || '' : '';
    window.__BUILD__ = build;

    // Same order as app.js detectLang(): saved choice, then browser languages, then Chinese.
    function pick() {
        try {
            const saved = localStorage.getItem('archive-lang');
            if (LANGS.includes(saved))
                return saved;
        } catch (e) {}
        const preferred = navigator.languages?.length ? navigator.languages : [navigator.language || ''];
        for (const locale of preferred) {
            if (!locale)
                continue;
            const [base, variant] = locale.toLowerCase().split(/[-_]/);
            const code = base === 'zh' && ['hant', 'tw', 'hk', 'mo'].includes(variant) ? 'zh-Hant' : base;
            if (LANGS.includes(code))
                return code;
        }
        return 'zh';
    }

    const lang = pick();
    // zh and zh-Hant are produced from the Chinese source text; every other language
    // loads en.js as its fallback pack, plus its own pack when it is not English.
    const files = [];
    if (lang !== 'zh' && lang !== 'zh-Hant') {
        files.push('js/i18n/en.js');
        if (lang !== 'en')
            files.push('js/i18n/' + lang + '.js');
        files.push('js/i18n/names.js');
    }
    if (lang === 'ja' || lang === 'zh-Hant')
        files.push('js/i18n/traditional.js');
    files.push('js/i18n/late.js', 'data/abilities.js', 'data/historical.js', 'data/world.js', 'js/app.js');

    function next(i) {
        if (i >= files.length)
            return;
        const el = document.createElement('script');
        el.src = files[i] + (build ? '?v=' + build : '');
        el.async = false;
        el.onload = () => next(i + 1);
        el.onerror = () => {
            console.error('failed to load ' + files[i]);
            next(i + 1);
        };
        document.head.appendChild(el);
    }
    next(0);
})();
