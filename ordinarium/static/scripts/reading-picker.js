/* The appointment supplies the citation. Only custom references are editable. */
function createReadingPicker(row, options, saved, preferred, policy) {
	const key = row.dataset.lessonKind
	const additional = row.classList.contains('extra-reading')
	const field = document.createElement('div')
	field.className = 'reading-picker'
	field.dataset.legacyType = 'lesson_override'
	field.dataset.lessonKey = key
	field.innerHTML = `
		<label class="plan-field"><span>Reading</span><select data-reading-choice></select></label>
		<label class="plan-field" hidden><span>Custom reference</span>
			<input data-legacy-lesson-custom-input type="text" maxlength="240" placeholder="John 3:16–18">
		</label>
		<label class="plan-field" hidden><span>Portion</span><select data-reading-portion></select></label>
		<div class="reading-preferences">
			<label class="plan-field"><span>Translation</span><select data-reading-source>
				<option value="ESV">English Standard Version</option><option value="NRSV">New Revised Standard Version</option><option value="NIV">New International Version</option>
				<option value="WEB">World English Bible</option>
			</select></label>
			<label class="plan-field"><span>Display</span><select data-reading-display>
				<option value="reference">Reference only</option>
				<option value="full">Full text</option>
			</select></label>
		</div>
		<small role="status"></small>`
	const choice = field.querySelector('[data-reading-choice]')
	const portion = field.querySelector('[data-reading-portion]')
	const custom = field.querySelector('input')
	const source = field.querySelector('[data-reading-source]')
	const display = field.querySelector('[data-reading-display]')
	const hint = field.querySelector('small')
	if (additional) choice.add(new Option('Omit this reading', 'omit'))
	for (const [index, item] of options.entries()) {
		choice.add(new Option((index ? 'Alternate · ' : 'Appointed · ') + item.long, item.id))
	}
	choice.add(new Option('Custom reference', 'custom'))
	const existing = row.dataset.lessonCustom
	const appointment = options.find(item => saved ? item.id === saved.appointment_id :
		existing && (item.long === existing || item.short === existing))
	if (appointment) choice.value = String(appointment.id)
	else if (existing) choice.value = 'custom'
	custom.value = existing || ''
	if (key.split(':')[0] === 'psalm' || key === 'vigil_psalm') {
		source.add(new Option('New Coverdale Psalter (2019)', 'NEW_COVERDALE'))
		source.previousElementSibling.textContent = 'Translation or Psalter'
	}
	policy.webDisabled ||= document.documentElement.dataset.webRetired === 'true'
	if (policy.webDisabled && saved?.source !== 'WEB') source.querySelector('[value="WEB"]').remove()
	source.value = saved?.source || (policy.webDisabled && preferred === 'WEB' ? 'ESV' : preferred)
	const preview = policy.esv ? createESVPreview(field, policy, () => {
		document.documentElement.dataset.webRetired = 'true'
		policy.webDisabled = true
		if (saved?.source !== 'WEB') source.querySelector('[value="WEB"]')?.remove()
		display.closest('label').hidden = true
	}) : null
	let webDisplay = saved?.display || 'reference'
	display.addEventListener('change', () => { webDisplay = display.value })

	function updateDisplay() {
		const web = source.value === 'WEB'
		display.options[1].disabled = !web
		display.value = web ? webDisplay : 'reference'
		const esv = preview && source.value === 'ESV' && !['custom', 'omit'].includes(choice.value)
		if (preview) preview.hidden = !esv
		if (policy.webDisabled && !web) display.closest('label').hidden = true
		else display.closest('label').hidden = false
		hint.textContent = choice.value === 'omit' ? 'This reading will be omitted.' :
			esv ? 'For personal reading only. Keep ESV text out of AI tools. The service and downloads show the reference.' :
			web ? 'If text is unavailable, the reference is kept for review.' :
			policy.webDisabled ? 'Only the reference will appear.' :
			'This edition provides references. Choose World English Bible to request full text.'
	}
	function updateChoice(initial = false) {
		custom.closest('label').hidden = choice.value !== 'custom'
		custom.required = choice.value === 'custom'
		custom.disabled = !custom.required
		field.querySelector('.reading-preferences').hidden = choice.value === 'omit'
		const item = options.find(o => String(o.id) === choice.value)
		portion.closest('label').hidden = !item?.short
		portion.replaceChildren()
		if (item?.short) {
			portion.add(new Option('Long · ' + item.long, 'long'))
			portion.add(new Option('Short · ' + item.short, 'short'))
			portion.value = initial && saved ? saved.portion : existing === item.long ? 'long' : 'short'
		}
		updateDisplay()
	}
	choice.addEventListener('change', () => updateChoice())
	source.addEventListener('change', updateDisplay)
	updateChoice(true)
	field.readingPatch = () => {
		const id = choice.value
		const mode = ['custom','omit'].includes(id) ? id :
			id === String(options[0]?.id) ? 'default' : 'canonical'
		return {
			lesson_key: key, mode, appointment_id: id, custom_passage: custom.value,
			source: mode === 'omit' ? 'ESV' : source.value,
			display: mode === 'omit' ? 'reference' : display.value,
			portion: portion.value || 'long'
		}
	}
	return field
}

function showReadingSummary(row, saved) {
	const summary = row.querySelector('[data-reading-summary]')
	if (!summary) return
	if (!saved) {
		if (row.classList.contains('extra-reading')) summary.textContent += ' · Not selected'
		return
	}
	summary.textContent = saved.mode === 'omit' ? 'Omitted' :
		[saved.citation, saved.source === 'NEW_COVERDALE' ? 'New Coverdale Psalter' : saved.source,
			saved.display === 'full' ? 'Full text' : 'Reference only'].join(' · ')
	const indicator = row.querySelector('[data-lesson-indicator]')
	if (indicator) indicator.hidden = saved.mode === 'default'
}

function createESVPreview(field, policy, retireWeb) {
	const panel = document.createElement('div')
	panel.className = 'esv-preview'
	panel.innerHTML = `
		<button class="plan-submit" type="button" aria-expanded="false">Preview ESV</button>
		<small role="status"></small>
		<div hidden>
			<p class="esv-text"></p>
			<a target="_blank" rel="noopener noreferrer">Read in context at ESV.org</a>
			<details>
				<summary>Copyright and use</summary>
				<p>For noncommercial reading only. Do not use ESV text with AI tools.</p>
				<a href="/copyright" target="_blank" rel="noopener noreferrer">ESV copyright and copying limits</a>
			</details>
		</div>`
	field.append(panel)
	const button = panel.querySelector('button')
	const content = panel.querySelector('div')
	const passage = panel.querySelector('.esv-text')
	const link = panel.querySelector('a')
	const status = panel.querySelector('small')
	let active
	field.clearPreview = () => {
		active?.abort()
		active = null
		button.setAttribute('aria-expanded', 'false')
		button.textContent = 'Preview ESV'
		content.hidden = true
		panel.querySelector('details').open = false
		link.removeAttribute('href')
		status.textContent = ''
		passage.replaceChildren()
	}
	field.addEventListener('change', field.clearPreview)
	button.addEventListener('click', async () => {
		if (active || !content.hidden) return field.clearPreview()
		const {lesson_key, appointment_id, portion} = field.readingPatch()
		const controller = new AbortController()
		active = controller
		status.textContent = 'Loading the passage…'
		button.textContent = 'Cancel preview'
		try {
			const response = await fetch(policy.esv, {
				method:'POST', headers:policy.headers, cache:'no-store', signal:controller.signal,
				body:new URLSearchParams({lesson_key, appointment_id, portion})
			})
			const data = await response.json()
			if (controller.signal.aborted || !field.isConnected) return
			field.clearPreview()
			if (response.status === 422) {
				status.textContent = 'This reading can’t be previewed. Your reference is unchanged.'
				return
			}
			if (!data.url?.startsWith('https://www.esv.org/')) throw new Error()
			link.href = data.url
			content.hidden = false
			button.setAttribute('aria-expanded','true')
			button.textContent = 'Close preview'
			if (!response.ok) {
				status.textContent = 'The preview is unavailable. Your reference is unchanged.'
				return
			}
			if (data.webRetired) retireWeb()
			status.textContent = data.reference
			for (const [i,part] of data.text.split(/\[(\d+)\]/).entries()) {
				if (i % 2) {
					const marker = document.createElement('sup')
					marker.textContent = part
					passage.append(marker)
				} else passage.append(part)
			}
		} catch {
			if (controller.signal.aborted) return
			field.clearPreview()
			status.textContent = 'Couldn’t load the preview. Try again or keep the reference.'
		}
	})
	return panel
}

window.addEventListener('pagehide', () => document.querySelector('.reading-picker')?.clearPreview?.())
