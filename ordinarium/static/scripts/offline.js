(() => {
    'use strict'
    const account = document.documentElement.dataset.readerAccount
    const shelf = document.getElementById('saved-services')
    const panel = document.querySelector('[data-download]')
    const OWNER = 'ordinarium.savedAccount'
    const ACTIVE = 'ordinarium.activeReaderAccount'
    const CLEARED = 'ordinarium.savedRemoved'
    const storageError = 'Device storage is unavailable. Check your browser settings and free space, then try again.'
    const owner = () => localStorage.getItem(OWNER)
    const loggedOut = () => document.cookie.split('; ').includes('offline_logout=1')
    const current = id => id && id === owner() && id === localStorage.getItem(ACTIVE) && !loggedOut()
    const dateLabel = (value, timeZone) => new Date(value).toLocaleString('en-US', {
        timeZone, weekday:'long', month:'long', year:'numeric', day:'numeric',
        hour:'numeric', minute:'2-digit', timeZoneName:'short'
    })
    const expiry = row => 'Available until ' + dateLabel(row.expires, row.zone)
    const details = row => (row.revision ? 'Revision ' + row.revision : 'Original version') + ' · Saved ' + dateLabel(row.saved, row.zone)
    let opened
    function database() {
        if (!opened) opened = new Promise((resolve, reject) => {
            const request = indexedDB.open('ordinarium-offline', 1)
            request.onupgradeneeded = () => request.result.createObjectStore('copies', {keyPath:'id'})
            request.onsuccess = () => resolve(request.result)
            request.onerror = () => reject(request.error)
        })
        return opened
    }
    // The previous copy survives even if updating fails after the write begins.
    async function transaction(change) {
        const db = await database()
        return new Promise((resolve, reject) => {
            const tx = db.transaction('copies', 'readwrite')
            const store = tx.objectStore('copies')
            const result = change(store)
            tx.oncomplete = () => resolve(result?.result)
            tx.onabort = () => reject(tx.error)
        })
    }
    async function copies() {
        const available = []
        await transaction(store => {
            const request = store.openCursor()
            request.onsuccess = () => {
                const cursor = request.result
                if (!cursor) return
                const row = cursor.value
                if (current(row.account) && Date.parse(row.expires) > Date.now()) available.push(row)
                else cursor.delete()
                cursor.continue()
            }
        })
        return available.sort((a,b) => b.saved.localeCompare(a.saved))
    }
    function announceRemoval(id) {
        localStorage.setItem(CLEARED, JSON.stringify([id, Date.now()]))
    }
    async function discard() {
        localStorage.removeItem(OWNER)
        await transaction(store => store.clear())
        document.cookie = 'offline_logout=; Max-Age=0; Path=/; SameSite=Lax'
    }
    async function install() {
        if (!navigator.serviceWorker || !window.caches) throw Error()
        await navigator.serviceWorker.register('/offline-worker.js')
        const ready = navigator.serviceWorker.ready.then(registration => new Promise(resolve => {
            const channel = new MessageChannel()
            channel.port1.onmessage = () => resolve()
            registration.active.postMessage('verify-shell', [channel.port2])
        }))
        await Promise.race([ready, new Promise((_, reject) => setTimeout(reject, 20000))])
    }

    function setupDownload(saved) {
        const id = panel.dataset.download.split('/')[2]
        const open = panel.querySelector('[data-save-copy]')
        const dialog = panel.querySelector('dialog')
        const summary = dialog.querySelector('[data-summary]')
        const retention = dialog.querySelector('[data-retention]')
        const issues = dialog.querySelector('ul')
        const save = dialog.querySelector('[data-download-now]')
        const cancel = dialog.querySelector('[data-cancel]')
        let controller
        let preview
        let existing = saved.find(row => row.id === id)
        if (existing) {
            open.textContent = 'Update offline copy'
            if (document.getElementById('text').dataset.readerVersion !== existing.version) {
                panel.querySelector('[data-offline-status]').textContent = 'A newer copy is available.'
            }
        }
        async function load(stamp, signal) {
            const response = await fetch(panel.dataset.download, {
                method:'POST', cache:'no-store', redirect:'error', signal,
                headers:{'X-CSRFToken':document.querySelector('[name=csrf-token]').content},
                body:new URLSearchParams({zone:Intl.DateTimeFormat().resolvedOptions().timeZone, stamp})
            })
            if (response.status === 409) return null
            if (!response.ok) throw Error()
            const row = await response.json()
            if (row.account !== account || row.id !== id) throw Error()
            return row
        }
        async function review(changed=false) {
            controller?.abort()
            controller = new AbortController()
            const {signal} = controller
            preview = null
            summary.textContent = 'Checking this service…'
            retention.hidden = issues.hidden = save.hidden = true
            save.disabled = false
            cancel.textContent = 'Cancel'
            try {
                const row = await load('', signal)
                if (signal.aborted) return
                preview = row
                const notice = row.blocked ? 'Correct these items in Plan before saving.' :
                    changed ? 'The service changed. Review the updated copy.' :
                    existing ? (row.stamp === existing.stamp ? 'Your saved copy is current.' : 'A newer copy is available.') : ''
                summary.textContent = [row.title, row.day].join(' · ') + (notice ? ' — '+notice : '')
                issues.replaceChildren(...row.messages.map(message => {
                    const li = document.createElement('li')
                    li.textContent = message
                    return li
                }))
                issues.hidden = !row.messages.length
                retention.hidden = save.hidden = row.blocked
                dialog.querySelector('[data-expiry]').textContent = expiry(row)
                save.textContent = existing ? 'Replace saved copy' : 'Save on this device'
            } catch {
                if (signal.aborted) return
                summary.textContent = 'Couldn’t check this service. Reconnect or sign in again.'
                save.textContent = 'Retry'
                save.hidden = false
            }
        }
        open.addEventListener('click', () => {
            dialog.showModal()
            review()
        })
        cancel.addEventListener('click', () => dialog.close())
        dialog.addEventListener('close', () => controller?.abort())
        save.addEventListener('click', async () => {
            if (!preview) return review()
            save.disabled = true
            summary.textContent = 'Saving this service…'
            const {signal} = controller
            let error = 'Couldn’t prepare the offline reader. Check your connection and browser storage.'
            try {
                await install()
                if (signal.aborted) return
                error = 'Couldn’t download this service. Reconnect and try again.'
                const row = await load(preview.stamp, signal)
                if (signal.aborted) return
                if (!row) return review(true)
                if (!row.html || row.blocked || row.stamp !== preview.stamp) throw Error()
                error = storageError
                if (loggedOut() || localStorage.getItem(ACTIVE) !== account) throw Error()
                localStorage.setItem(OWNER, account)
                let stored = false
                await transaction(store => {
                    const prior = store.get(row.id)
                    prior.onsuccess = () => {
                        if (!current(account) || signal.aborted ||
                            prior.result?.saved !== existing?.saved ||
                            prior.result?.expires !== existing?.expires) return
                        store.put(row)
                        stored = true
                    }
                })
                if (signal.aborted) return
                if (!stored) {
                    summary.textContent = 'The saved copy changed in another tab. Reload before saving.'
                    save.hidden = true
                    cancel.textContent = 'Close'
                    cancel.focus()
                    return
                }
                open.textContent = 'Update offline copy'
                existing = row
                panel.querySelector('[data-offline-status]').textContent = ''
                retention.hidden = issues.hidden = save.hidden = true
                cancel.textContent = 'Done'
                summary.textContent = 'Saved on this device. ' + expiry(row)
                showLinks(true)
                cancel.focus()
            } catch {
                if (signal.aborted) return
                summary.textContent = error + (existing ? ' Your previous copy hasn’t been replaced.' : '')
                save.disabled = false
                save.textContent = 'Retry'
            }
        })
    }
    function showLinks(visible) {
        document.querySelectorAll('[data-saved-link]').forEach(link => { link.hidden = !visible })
    }
    function element(tag, text) {
        const node = document.createElement(tag)
        node.textContent = text
        return node
    }
    function action(parent, text, run) {
        const button = element('button', text)
        button.type = 'button'
        button.addEventListener('click', run)
        parent.append(button)
        return button
    }
    let reading
    async function openCopy(selected) {
        let row
        try {
            row = await transaction(store => store.get(selected.id))
        } catch {
            shelf.querySelector('[role=status]').textContent = storageError
            return
        }
        if (!row || row.saved !== selected.saved) return location.reload()
        if (!current(row.account) || Date.parse(row.expires) <= Date.now()) return location.reload()
        const template = document.createElement('template')
        template.innerHTML = row.html
        const reader = template.content.querySelector('#text')
        reader.querySelector('[data-reader-info]').textContent = [row.day, details(row), expiry(row)].join(' · ')
        shelf.hidden = true
        shelf.after(reader)
        reading = row
        window.addEventListener('worship-exit', () => location.replace('/saved'), {once:true})
        window.startWorship()
    }
    function library(rows) {
        const status = shelf.querySelector('[role=status]')
        const list = shelf.querySelector('section')
        list.replaceChildren()
        status.textContent = rows.length ? 'Available on this device without a connection.' :
            'No saved copies here. Open a service online and choose Save offline in View.'
        for (const row of rows) {
            const item = element('article','')
            const actions = element('div','')
            actions.className = 'offline-actions'
            item.append(element('h2',row.title), element('p',row.day+' · '+row.rite),
                element('p',details(row)), element('p',expiry(row)))
            for (const message of row.messages) item.append(element('p', message))
            item.append(actions)
            list.append(item)
            action(actions, 'Celebrate', () => openCopy(row)).className = 'primary-action'
            if (navigator.onLine) {
                const update = element('a', 'View online')
                update.href = '/service/' + encodeURIComponent(row.id) + '/view'
                actions.append(update)
            }
            action(actions, 'Keep a week longer', async () => {
                try {
                    const expires = new Date(Date.parse(row.expires)+7*86400000).toISOString()
                    await transaction(store => {
                        const request = store.get(row.id)
                        request.onsuccess = () => {
                            if (current(row.account) && request.result?.saved === row.saved &&
                                    request.result?.expires === row.expires && Date.parse(row.expires)>Date.now()) {
                                store.put({...row, expires})
                            }
                        }
                    })
                    const latest = await copies()
                    library(latest)
                    status.textContent = latest.some(copy => copy.id === row.id && copy.expires === expires) ?
                        'Updated. ' + expiry({...row, expires}) : 'This copy has changed. Check the saved services list.'
                } catch { status.textContent = storageError }
            })
            action(actions, 'Remove', async () => {
                if (!confirm('Remove this saved copy from this device?')) return
                try {
                    await transaction(store => {
                        const request = store.get(row.id)
                        request.onsuccess = () => {
                            if (current(row.account) && request.result?.saved === row.saved) store.delete(row.id)
                        }
                    })
                    announceRemoval(row.id)
                    const latest = await copies()
                    library(latest)
                    status.textContent = latest.some(copy => copy.id === row.id) ?
                        'This copy changed. Review it before removing it.' : 'Saved copy removed.'
                } catch { status.textContent = storageError }
            })
        }
    }
    async function init() {
        if (loggedOut()) {
            localStorage.removeItem(ACTIVE)
            await discard()
        }
        if (account) {
            localStorage.setItem(ACTIVE, account)
            if (owner() && !current(account)) await discard()
        }
        if (!shelf && !panel && !document.querySelector('[data-saved-link]')) return
        const rows = owner() ? await copies() : []
        showLinks(rows.length > 0)
        if (shelf) library(rows)
        if (panel) setupDownload(rows)
    }
    window.addEventListener('storage', event => {
        if (!event.key || [ACTIVE, OWNER, CLEARED].includes(event.key)) {
            if (shelf && (!reading || !current(reading.account) ||
                (event.key === CLEARED && JSON.parse(event.newValue || '[]')[0] === reading.id))) {
                location.reload()
            }
        }
    })
    window.addEventListener('pageshow', event => {
        if (event.persisted && (shelf || panel)) location.reload()
    })
    init().catch(() => {
        if (shelf) shelf.querySelector('[role=status]').textContent = storageError
        if (panel) panel.querySelector('[data-save-copy]').addEventListener('click', () => alert(storageError))
    })
})()
