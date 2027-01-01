// Only the anonymous reader shell is cached. Private copies live in IndexedDB.
const CACHE = 'ordinarium-shell-1'
const SHELL = '/static/saved.html'
const resources = [
    SHELL, '/static/styles/style.css', '/static/styles/worship.css', '/static/styles/offline.css',
    '/static/scripts/offline.js', '/static/scripts/reading-size.js', '/static/scripts/worship.js',
    '/static/fonts/newsreader-latin-wght-normal.woff2', '/static/fonts/newsreader-latin-wght-italic.woff2',
    '/static/images/cross.svg',
]
self.addEventListener('install', event => event.waitUntil((async () => {
    const cache = await caches.open(CACHE)
    // addAll is atomic. Do not replace a working shell on an interrupted upgrade.
    await cache.addAll(resources.map(path => new Request(path, {cache:'reload', redirect:'error'})))
    await self.skipWaiting()
})()))
self.addEventListener('activate', event => event.waitUntil((async () => {
    for (const key of await caches.keys()) {
        if (key.startsWith('ordinarium-shell-') && key !== CACHE) await caches.delete(key)
    }
    await self.clients.claim()
})()))
self.addEventListener('fetch', event => {
    const request = event.request
    const url = new URL(request.url)
    if (url.origin !== location.origin || request.method !== 'GET') return
    const path = url.pathname
    const cached = async key => (await caches.open(CACHE)).match(key)
    if (request.mode === "navigate") {
        if (path === '/saved') event.respondWith(cached(SHELL).then(r => r || fetch(request)))
        else if (path === '/' || /^\/service\/\d+\/view$/.test(path)) {
            event.respondWith(fetch(request).catch(() => cached(SHELL)))
        }
    } else if (resources.includes(path)) {
        event.respondWith((async () => {
            const client = event.clientId && await self.clients.get(event.clientId)
            if (client && new URL(client.url).pathname === '/saved') {
                const hit = await cached(path)
                if (hit) return hit
            }
            return fetch(request).catch(() => cached(path))
        })())
    }
})
self.addEventListener('message', event => {
    if (event.data !== 'verify-shell') return
    event.waitUntil((async () => {
        const cache = await caches.open(CACHE)
        if (!(await Promise.all(resources.map(path => cache.match(path)))).every(Boolean)) {
            await cache.addAll(resources.map(path => new Request(path, {cache:'reload', redirect:'error'})))
        }
        event.ports[0].postMessage('ready')
    })())
})
