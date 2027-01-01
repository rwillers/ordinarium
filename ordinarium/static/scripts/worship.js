(() => {
	// Also used by the offline shell after it inserts a saved reader.
	let stop
	window.startWorship = function startWorship() {
		const reader = document.querySelector('#text[data-reader-key]')
		if (!reader || stop) return stop
		window.setupReadingSize?.(reader)
		const bar = reader.querySelector('.worship-bar')
		const launch = reader.querySelector('[data-celebrate]')
		const panel = reader.querySelector('[data-section-panel]')
		const list = panel.querySelector('[data-section-list]')
		const open = bar.querySelector('[data-sections]')
		const now = bar.querySelector('[data-now]')
		const resume = reader.querySelector('.worship-resume')
		const lifetime = new AbortController()
		const {signal} = lifetime
		const on = (node, type, fn) => node.addEventListener(type, fn, {signal})
		const rows = [...reader.querySelectorAll('.text-element[data-reader-token]')]
		const sections = rows.map(row => ({
			token: row.dataset.readerToken,
			title: row.dataset.readerTitle || row.querySelector('h3')?.innerText || 'Untitled section',
			blocks: [...row.children].filter(node => !node.matches('.text-carousel-dots'))
		}))
		sections.unshift({token: 'start', title: 'Beginning', blocks: [reader.querySelector('h1')]})
		const order = sections.map(section => section.token)
		const key = 'ordinarium.position.' + reader.dataset.readerKey
		const version = reader.dataset.readerVersion
		const positionStatus = panel.querySelector('[data-position-status]')
		const unavailable = () => {
			positionStatus.textContent = 'This browser can’t remember your place. Keep this page open.'
		}
		let saved
		try { saved = JSON.parse(localStorage.getItem(key)) } catch { unavailable() }

		// In fallback mode keep the rest of the page out of keyboard and
		// screen-reader navigation. Leave previously inert elements alone.
		const background = []
		for (let node = reader; node !== document.body; node = node.parentElement) {
			for (const sibling of node.parentElement.children) {
				if (sibling === node || sibling.inert) continue
				sibling.inert = true
				background.push(sibling)
			}
		}
		reader.classList.add('worship-active')
		bar.hidden = false
		reader.scrollTop = 0
		const buttons = []
		now.textContent = ''
		let position = {index: 0, paragraph: 0, fraction: 0}
		let pending = false
		let readingWidth = reader.clientWidth
		function setPosition(index, paragraph, fraction) {
			if (position.index !== index || !now.textContent) {
				buttons[position.index]?.removeAttribute('aria-current')
				buttons[index].setAttribute('aria-current', 'location')
				now.textContent = sections[index].title
			}
			position = {index, paragraph, fraction}
		}
		function measure() {
			// A resize can dispatch scroll before ResizeObserver. Keep the old
			// paragraph until the new layout has been positioned. A modal can
			// also scroll its parent while moving focus between controls.
			if (pending || signal.aborted || readingWidth !== reader.clientWidth ||
				reader.querySelector('dialog[open]')) return
			const top = bar.getBoundingClientRect().bottom + 12
			for (const [i, section] of sections.entries()) {
				for (const [j, node] of section.blocks.entries()) {
					const rect = node.getBoundingClientRect()
					if (rect.height && rect.bottom > top) {
						setPosition(i, j, Math.max(0, (top - rect.top) / rect.height))
						return
					}
				}
			}
		}
		function save() {
			if (pending) return
			try {
				localStorage.setItem(key, JSON.stringify({version, order, ...position}))
			} catch { unavailable() }
		}
		function jump(index, paragraph = 0, fraction = 0, focus = false) {
			pending = false
			resume.hidden = true
			const section = sections[index]
			const block = section.blocks[paragraph]
			const target = block?.offsetHeight ? block : section.blocks.find(node => node.offsetHeight) || rows[index - 1]
			const rect = target.getBoundingClientRect()
			const scale = reader.getBoundingClientRect().width / reader.offsetWidth || 1
			reader.scrollTop += (rect.top - bar.getBoundingClientRect().bottom - 12 +
				(target === block ? fraction * rect.height : 0)) / scale
			if (index === 0) reader.scrollTop = 0
			if (focus) {
				target.tabIndex = -1
				target.focus({preventScroll: true})
			}
			measure()
		}
		list.replaceChildren()
		for (const [index, section] of sections.entries()) {
			const button = document.createElement('button')
			button.type = 'button'
			button.textContent = section.title
			on(button, 'click', () => {
				panel.close()
				jump(index, 0, 0, true)
				save()
			})
			list.append(button)
			buttons.push(button)
		}
		setPosition(0, 0, 0)
		on(open, 'click', () => {
			panel.showModal()
			panel.scrollTop = 0
		})
		on(panel.querySelector('[data-close]'), 'click', () => panel.close())
		on(panel, 'close', () => {
			if (document.activeElement === document.body) open.focus({preventScroll: true})
		})
		let saveTimer, frame
		on(reader, 'scroll', () => {
			if (frame) return
			frame = requestAnimationFrame(() => {
				frame = null
				measure()
				clearTimeout(saveTimer)
				saveTimer = setTimeout(save, 250)
			})
		})
		function reposition() {
			readingWidth = reader.clientWidth
			reader.style.setProperty('--bar-height', bar.offsetHeight + 12 + 'px')
			if (!pending) jump(position.index, position.paragraph, position.fraction)
		}
		const resize = new ResizeObserver(reposition)
		resize.observe(reader)
		resize.observe(bar)
		on(reader, 'reader-resize', reposition)
		for (const dialog of reader.querySelectorAll('dialog')) on(dialog, 'close', reposition)
		document.fonts.ready.then(() => { if (!signal.aborted) reposition() })
		on(window, 'pagehide', () => { measure(); save() })

		// Wake lock is an explicit, per-session choice. A hidden tab loses
		// its lock, and a delayed grant must not outlive Celebrate.
		const wake = panel.querySelector('[data-wake]')
		const status = panel.querySelector('[data-wake-status]')
		let lock, requesting = false
		wake.checked = false
		wake.disabled = !navigator.wakeLock
		status.textContent = wake.disabled ? 'Screen wake lock isn’t available in this browser.' : ''
		async function updateWake() {
			if (!wake.checked || document.hidden || signal.aborted) {
				const old = lock
				lock = null
				old?.release().catch(() => {})
				if (!wake.disabled) status.textContent = ''
				return
			}
			if (lock || requesting) return
			requesting = true
			try {
				const grant = await navigator.wakeLock.request('screen')
				if (!wake.checked || document.hidden || signal.aborted) {
					await grant.release()
					return
				}
				lock = grant
				status.textContent = 'Screen will stay awake during worship.'
				grant.addEventListener('release', () => {
					if (lock !== grant) return
					lock = null
					if (document.hidden) return
					wake.checked = false
					status.textContent = 'Your device released the screen lock. You can try again.'
				}, {once: true})
			} catch {
				if (signal.aborted) return
				wake.checked = false
				status.textContent = 'Unable to keep the screen awake. Check your device settings.'
			} finally {
				requesting = false
			}
		}
		on(wake, 'change', updateWake)
		on(document, 'visibilitychange', () => {
			if (document.hidden) { measure(); save() }
			updateWake()
		})

		stop = () => {
			measure()
			save()
			lifetime.abort()
			cancelAnimationFrame(frame)
			clearTimeout(saveTimer)
			resize.disconnect()
			updateWake()
			if (document.fullscreenElement === reader) document.exitFullscreen().catch(() => {})
			reader.querySelectorAll('dialog[open]').forEach(dialog => dialog.close())
			bar.hidden = resume.hidden = true
			reader.classList.remove('worship-active')
			background.forEach(node => { node.inert = false })
			stop = undefined
			launch?.focus()
			reader.dispatchEvent(new CustomEvent('worship-exit', {bubbles: true}))
		}
		on(bar.querySelector('[data-exit]'), 'click', stop)
		on(document, 'keydown', event => {
			if (event.key === 'Escape' && !reader.querySelector('dialog[open]')) stop()
		})
		on(document, 'fullscreenchange', () => {
			if (!document.fullscreenElement) stop()
		})
		if (document.fullscreenEnabled && reader.requestFullscreen) {
			reader.requestFullscreen().catch(() => {}) // The fixed reader remains available.
		}
		open.focus({preventScroll: true})

		if (Array.isArray(saved?.order) && Number.isInteger(saved.index) && saved.index > 0 &&
			saved.index < saved.order.length) {
			const index = order.indexOf(saved.order[saved.index])
			if (saved.version === version && index > 0) {
				jump(index, saved.paragraph, Number.isFinite(saved.fraction) ? saved.fraction : 0)
			} else {
				// If a section disappeared, offer the nearest surviving neighbor
				// in the old order, favoring the next section on a tie.
				let nearest = index
				for (let offset = 1; nearest < 1 && offset < saved.order.length; offset++) {
					nearest = order.indexOf(saved.order[saved.index + offset])
					if (nearest < 1) nearest = order.indexOf(saved.order[saved.index - offset])
				}
				pending = true
				resume.hidden = false
				resume.querySelector('[role=status]').textContent = index > 0 ?
					'The service has changed. You can resume at the start of your last section.' :
					'Your previous section is no longer here. You can resume nearby.'
				const next = resume.querySelector('[data-continue]')
				next.hidden = nearest < 1
				if (!next.hidden) next.textContent = 'Continue at ' + sections[nearest].title
				on(next, 'click', () => jump(nearest, 0, 0, true))
				on(resume.querySelector('[data-begin]'), 'click', () => jump(0, 0, 0, true))
			}
		}
		return stop
	}
	const launch = document.querySelector('[data-celebrate]')
	if (launch) {
		launch.hidden = false
		launch.addEventListener('click', () => window.startWorship())
	}
})()
