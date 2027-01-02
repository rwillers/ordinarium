// Serialize editor writes so each request uses the revision returned by the last.
function createServiceSaver({ revision, savePlan, saveCustom, status, error, applyHistory }) {
	let tail = Promise.resolve()
	let writes = 0
	let conflict = false
	let leaving = false
	let restoring = false
	const problem = document.querySelector('#save-problem')
	const retry = document.querySelector('#retry-save')
	const reload = document.querySelector('#reload-service')
	const versions = document.querySelector('#versions')
	const undo = document.querySelector('[data-history] [value="undo"]')
	const redo = document.querySelector('[data-history] [value="redo"]')
	let message = 'Another tab changed this service. Copy any unsaved text before reloading. Reloading discards your local changes.'

	function showError(text) {
		error(conflict ? message : text)
		problem.hidden = !text && !conflict
		retry.hidden = conflict || !(plan.dirty || custom.dirty)
		reload.hidden = !conflict
		if (text || conflict) {
			status('Not saved', 'error')
		}
	}

	function write(url, options, historyAction) {
		writes++
		const task = tail.then(async () => {
			if (conflict) throw new Error(message)
			const progress = { undo: 'Undoing…', redo: 'Redoing…' }
			status(progress[historyAction] || 'Saving…', 'saving')
			const response = await fetch(url, {
				...options,
				headers: { ...options.headers, 'X-Service-Revision': String(revision) },
				signal: AbortSignal.timeout(30000)
			})
			if (response.status === 409) {
				conflict = true
				showError(message)
				throw new Error(message)
			}
			const next = response.headers.get('X-Service-Revision')
			if (historyAction && !response.ok) throw new Error('History request failed')
			if (!response.ok) {
				const data = await response.clone().json().catch(() => null)
				showError(data?.error || 'Could not save. Check your connection and try again.')
				return response
			}
			if (!next || Number(next) !== revision + 1) {
				throw new Error('Save was not confirmed. Check your session and try again.')
			}
			revision = Number(next)
			document.querySelectorAll('[data-history] [name="revision"]').forEach(field => field.value = next)
			if (historyAction) {
				const data = await response.json()
				if (!data.ok || typeof data.rows !== 'string') throw new Error('Missing history result')
				applyHistory(data)
				undo.disabled = !data.has_undo
				redo.disabled = !data.has_redo
			} else {
				undo.disabled = false
				redo.disabled = true
			}
			const stage = document.querySelector('[data-plan-stage]')
			if (stage) stage.textContent = 'Draft'
			document.dispatchEvent(new CustomEvent('service-saved', { detail: revision }))
			status('Saved', 'saved')
			showError('')
			return response
		}).catch(cause => {
			if (historyAction && !conflict) {
				// Never automatically repeat a history step after an ambiguous response.
				conflict = true
				message = 'Could not confirm the history change. Reload the latest service before continuing.'
			}
			showError('Save was not confirmed. Check your connection and retry.')
			throw cause
		}).finally(() => { writes-- })
		tail = task.catch(() => {})
		return task
	}

	function debounceSave(save) {
		let timer, running
		let generation = 0
		const state = {
			dirty: false,
			schedule(delay) {
				generation++
				state.dirty = true
				if (!conflict) status('Unsaved', 'pending')
				clearTimeout(timer)
				timer = setTimeout(state.flush, delay)
			},
			discard() {
				clearTimeout(timer)
				state.dirty = false
			},
			async flush() {
				clearTimeout(timer)
				if (running) return running
				running = (async () => {
					while (state.dirty) {
						const before = generation
						if (conflict || !await save()) {
							if (problem.hidden) showError('Changes are still unsaved. Check your entries and retry.')
							return false
						}
						if (generation === before) state.dirty = false
					}
					return true
				})().finally(() => { running = null })
				return running
			}
		}
		return state
	}

	const plan = debounceSave(savePlan)
	const custom = debounceSave(saveCustom)
	const pending = () => writes || plan.dirty || custom.dirty
	async function flush() {
		do {
			if (conflict || !await plan.flush() || !await custom.flush()) return false
			await tail
		} while (pending())
		return !conflict
	}
	async function changeHistory(form, button) {
		if (restoring || conflict) return
		restoring = true
		// Keep the live status and history controls accessible while edits are locked.
		const locked = document.querySelectorAll(
			'#editable-liturgy, #page :is(.plan-header, .plan-list-wrapper, .plan-meta, #plan-observance-row, #show-versions):not([inert])'
		)
		const action = button.value
		locked.forEach(node => node.inert = true)
		form.setAttribute('aria-busy', 'true')
		try {
			if (!await flush()) return
			// A pending save can invalidate redo. Build the form only after
			// the last save has updated the revision and button availability.
			if (button.disabled) return
			const body = new FormData(form)
			body.set('action', action)
			await write(form.getAttribute('action'), {
				method: 'POST', body, headers: { Accept: 'application/json' }
			}, action)
		} catch {
			// The save queue reports failures, including conflicts.
		} finally {
			locked.forEach(node => node.inert = false)
			form.removeAttribute('aria-busy')
			restoring = false
			const next = button.disabled ? (button === undo ? redo : undo) : button
			if (conflict) reload.focus({ preventScroll: true })
			else if (form.contains(document.activeElement) || document.activeElement === document.body) {
				const target = next.disabled ? document.querySelector('#show-versions') : next
				target.focus({ preventScroll: true })
			}
		}
	}

	const versionDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
	versions.querySelectorAll('time').forEach(time => {
		const date = new Date(time.dateTime)
		if (!Number.isNaN(date.getTime())) time.textContent = versionDate.format(date)
	})
	retry.addEventListener('click', flush)
	document.querySelector('#show-versions').addEventListener('click', async () => {
		if (await flush()) versions.showModal()
	})
	versions.querySelector('[data-close-versions]').addEventListener('click', () => versions.close())
	window.addEventListener('beforeunload', event => {
		if (!leaving && (restoring || pending() || conflict)) {
			event.preventDefault()
			event.returnValue = true
		}
	})
	document.addEventListener('visibilitychange', () => {
		if (document.hidden && pending()) flush()
	})
	document.addEventListener('click', async event => {
		const link = event.target.closest('a[href]')
		if (!link || link.hasAttribute('data-manage-links') || link.getAttribute('href').startsWith('#') || event.defaultPrevented) return
		if (link === reload) {
			if (!confirm('Discard unsaved changes and reload the latest service?')) event.preventDefault()
			else leaving = true
			return
		}
		if (!pending() && !conflict) return
		event.preventDefault()
		if (await flush()) window.location.assign(link.href)
	}, true)
	document.addEventListener('submit', async event => {
		const form = event.target
		if (!form.matches('[data-history], #service-copy-modal form, #pco-modal form')) return
		if (form === undo.form && [undo, redo].includes(event.submitter)) {
			event.preventDefault()
			changeHistory(form, event.submitter)
			return
		}
		if (event.submitter?.value === 'restore' && !confirm('Restore this version? You can undo this change.')) {
			event.preventDefault()
			return
		}
		if (!pending() && !conflict) return
		event.preventDefault()
		event.stopImmediatePropagation()
		if (await flush()) form.requestSubmit(event.submitter || undefined)
	}, true)
	return { write, flush, plan, custom, showError, get conflict() { return conflict } }
}
