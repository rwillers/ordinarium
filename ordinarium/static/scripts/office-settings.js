// Use Plan's serialized, revision-aware save queue for Office and special liturgy settings.
function bindOfficePreviews() {
	const esv = document.querySelector('#office-settings').dataset.preview
	if (!esv) return
	const fields = document.querySelectorAll('[data-office-reading]')
	for (const field of fields) {
		const key = field.dataset.officeReading
		const option = readingChoices[key]?.[0]
		if (option?.id == null || option.preview_eligible === false) continue
		field.readingPatch = () => ({ lesson_key: key, appointment_id: option.id, portion: 'long' })
		const panel = createESVPreview(field, { esv, headers: csrfHeaders }, () => {
			document.documentElement.dataset.webRetired = 'true'
		})
		// Clear the earlier passage, including any pending request, before opening another.
		panel.addEventListener('click', () => {
			for (const other of fields) if (field !== other) other.clearPreview?.()
		}, true)
	}
}

bindOfficePreviews()
window.addEventListener('pagehide', () => {
	document.querySelectorAll('[data-office-reading]').forEach(field => field.clearPreview?.())
})

;(() => {
	const dialog = document.querySelector('#office-settings')
	const form = dialog.querySelector('form')
	const error = form.querySelector('[role=alert]')
	const fields = [...form.querySelectorAll('input[type=text], select, [data-lesson-order]')]
    const collects = [...form.querySelectorAll('[data-collects] input')]
    const replacements = [['night_psalms','psalm_selection'], ['night_reading','first']]
        .map(pair => pair.map(key => form.elements.namedItem('office.'+key))).filter(([select]) => select)
	const vigil = dialog.dataset.liturgy === 'vigil' ? createVigilSettings(form) : null
	let busy = false
	let initial

	function values() {
		const result = Object.fromEntries(fields.map(field => [field.name, field.disabled && !field.name.startsWith('special.person_') ? (field.options?.[0].value || '') : field.value.trim()]))
        for (const [select,input] of replacements) {
            if (select.value !== 'custom') result[input.name] = ''
        }
        if (collects.length) result[collects[0].name] = collects.filter(el => el.checked).map(el => el.value)
        return result
	}

	function changes() {
		return Object.entries(values()).filter(([key, value]) => JSON.stringify(initial[key]) !== JSON.stringify(value))
	}

    let requestNumber = 0
    let participantKeys
    const visibility = form.dataset.visibility
    const display = form.elements.namedItem('special.include_names')
    if (visibility) {
        for (const group of form.querySelectorAll('details')) {
            group.addEventListener('toggle', () => {
                if (group.open && dialog.open) group.querySelector('summary').scrollIntoView({block:'nearest'})
            })
        }
        form.addEventListener('input', event => {
            if (event.target.name.startsWith('special.person_')) display.value = 'omit'
        })
    }

    async function updatePastoralFields() {
        const number = ++requestNumber
        const submit = form.querySelector('[type=submit]')
        submit.disabled = true
        const options = Object.fromEntries(fields.filter(field => field.options && field !== display)
            .map(field => [field.name, field.value]))
        try {
            const response = await fetch(visibility, {
                method: 'POST',
                headers: { ...csrfHeaders, 'Content-Type': 'application/json' },
                body: JSON.stringify(options)
            })
            const data = await response.json()
            if (number !== requestNumber) return
            const active = new Set(data.fields)
            if (!response.ok || !active.size) throw new Error()
            const participants = data.fields.filter(key => key.startsWith('special.person_')).join()
            if (participantKeys != null && participants !== participantKeys) display.value = 'omit'
            participantKeys = participants
            for (const field of fields) {
                if (data.defaults[field.name]) field.options[0].textContent = data.defaults[field.name]
                field.closest('label').hidden = field.disabled = !active.has(field.name)
            }
            for (const group of form.querySelectorAll('details')) {
                group.hidden = !group.querySelector('label:not([hidden])')
            }
            error.textContent = ''
            submit.disabled = false
        } catch {
            if (number === requestNumber) error.textContent = 'Unable to check the settings. Reopen them to try again.'
        }
    }

    function refreshFields(event) {
        if (visibility) {
            if (!event) participantKeys = null
            if (!event || (event.target.options && event.target !== display)) updatePastoralFields()
            return
        }
		for (const [select,input] of replacements) {
            input.required = select.value === 'custom'
            input.disabled = !input.required
            input.closest('label').hidden = !input.required
        }
        const current = Object.fromEntries(fields.map(field => [field.name, field.value]))
		const toggle = (key, visible) => {
			const field = form.elements.namedItem('office.' + key)
			if (field) field.closest('label').hidden = !visible
		}
        if (dialog.dataset.liturgy === 'ash') {
            const authorized = current['special.leader'] === 'authorized'
            form.querySelector('[data-authorization]').hidden = !authorized
            const communion = form.elements.namedItem('special.communion')
            communion.closest('label').hidden = authorized
            if (authorized) communion.value = 'no'
            form.elements.namedItem('special.absolution').closest('label').hidden = authorized
            return
        }
        const show = (name, visible) => {
            const field = form.elements.namedItem('special.' + name)
            field.closest('label').hidden = field.disabled = !visible
        }
        const rite = dialog.dataset.liturgy
        if (vigil) return vigil.refresh(current, show)
        if (rite === 'maundy') {
            show('address', current['special.washing'] === 'yes')
            form.querySelector('[data-sentences]').hidden = current['special.sentences'] !== 'yes'
            return
        }
        if (rite === 'palm' || rite === 'friday') {
            const passion = current['special.order'] !== 'palms'
            const parts = current['special.readers'] === 'parts'
            if (rite === 'palm') {
                const palms = current['special.order'] !== 'eucharist'
                show('palm_leader', !passion)
                show('procession', palms)
                show('halt', palms && current['special.procession'] === 'yes')
                show('creed', current['special.order'] === 'both')
                show('psalm', passion)
            } else {
                show('reserved', current['special.friday_leader'] === 'priest')
            }
            show('passion', passion)
            show('readers', passion)
            show('reader', passion && !parts)
            for (const name of ['narrator', 'jesus', 'pilate', 'others', 'crowd']) {
                show(name, passion && parts)
            }
            form.elements.namedItem('special.readers').closest('details').hidden = !passion
            return
        }
        const litany = current['office.mission'] === 'litany'
        const note = form.querySelector('[data-litany-note]')
        if (note) note.hidden = !litany
        for (const key of ['thanksgiving','chrysostom','alleluia','dismissal']) toggle(key, !litany)
        const sermon = form.elements.namedItem('office.sermon')
        if (sermon) {
            for (const option of sermon.options) {
                option.disabled = litany && ['prayers','end'].includes(option.value)
            }
            if (sermon.selectedOptions[0]?.disabled) sermon.value = 'lessons'
        }
        for (const [key, cycle] of [['psalm_selection','psalms'],['first','lessons']]) {
            const field = form.elements.namedItem('office.' + key)
            if (!field?.dataset.originalList && field?.list) field.dataset.originalList = field.list.id
            if (field?.dataset.originalList) {
                if (current['office.' + cycle] === initial['office.' + cycle]) field.setAttribute('list',field.dataset.originalList)
                else field.removeAttribute('list')
            }
        }
		toggle('absolution', current['office.officiant'] === 'priest' && current['office.confession'] !== 'omit')
		toggle('distribution', current['office.lessons'] === 'two-year')
		toggle('pair', current['office.principal'] === 'yes' || current['office.holy_day'] === 'yes')
	}
	form.addEventListener('change', refreshFields)

	for (const trigger of document.querySelectorAll('[data-office-open]')) {
		trigger.addEventListener('click', () => {
			if (saver.conflict || document.querySelector('[data-history][aria-busy=true]')) return
			for (const field of fields) {
				field.disabled = false
				field.value = serviceOptionValues[field.name] || field.options?.[0].value || ''
			}
			for (const [select,input] of replacements) {
                if (input.value) select.value = 'custom'
            }
            for (const box of collects) box.checked = (serviceOptionValues[box.name] || []).includes(box.value)
            vigil?.reset()
            initial = values()
			refreshFields()
			error.textContent = ''
			for (const [index, group] of [...form.querySelectorAll('details')].entries()) {
				group.open = index === 0
			}
			dialog.showModal()
			form.querySelector('.office-groups').scrollTop = 0
		})
	}

	window.addEventListener('beforeunload', event => {
		if (dialog.open && changes().length) {
			event.preventDefault()
			event.returnValue = true
		}
	})
	dialog.addEventListener('cancel', event => {
		if (busy) event.preventDefault()
	})
	form.querySelector('[data-office-close]').addEventListener('click', () => dialog.close())

	form.addEventListener('submit', async event => {
		event.preventDefault()
		if (busy || (vigil && !vigil.valid())) return
		const patch = {}
		for (const [key, value] of changes()) {
			if (Array.isArray(value)) {
                patch[key] = value.length ? value : null
                continue
            }
            if (key.startsWith('office.night_') && value === 'custom') continue
            const first = form.elements.namedItem(key).options?.[0].value
			patch[key] = !value || value === first ? null : value
		}
		if (visibility && Object.keys(patch).length) {
            patch[display.name] = display.disabled || display.value !== 'show' ? null : 'show'
        }
        if (!Object.keys(patch).length) return dialog.close()
		error.textContent = ''
		busy = true
		form.inert = true
		form.setAttribute('aria-busy', 'true')
		try {
			if (!await saver.flush()) throw new Error('Save the other edits in your plan before changing these settings.')
			const response = await saver.write(form.action, {
				method: 'POST',
				headers: { ...csrfHeaders, 'Content-Type': 'application/json', Accept: 'application/json' },
				body: JSON.stringify({ option_values: patch })
			})
			const result = await response.json()
			if (!response.ok || !result.ok) throw new Error(result.error || 'Check your selections and try again.')
			dialog.close()
			location.reload()
		} catch (cause) {
			error.textContent = saver.conflict ? 'Another tab changed the plan. Close settings and reload the service.' :
				cause.message || 'Could not save your choices. Try again.'
		} finally {
			busy = false
			form.inert = false
			form.removeAttribute('aria-busy')
		}
	})
})()
