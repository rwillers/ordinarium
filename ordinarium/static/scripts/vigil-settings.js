// A lesson, response and collect move together by the BCP lesson number.
function createVigilSettings(form) {
    const find = name => form.elements.namedItem('special.' + name)
    const order = find('lessons')
    const lessons = order.closest('fieldset')
    const selected = lessons.querySelector('[data-selected-lessons]')
    const available = lessons.querySelector('[data-available-lessons]')
    const status = lessons.querySelector('[data-lesson-count]')
    const add = lessons.querySelector('[data-add-lesson]')
    add.addEventListener('click', () => checkbox(available.firstElementChild).focus())
    const rows = [...available.children]
    const number = row => row.dataset.number
    const checkbox = row => row.querySelector('input')
    const move = (row, delta) => row.querySelector('[data-move="' + delta + '"]')

    function updateOrder() {
        const chosen = [...selected.children]
        order.value = chosen.map(number).join(',')
        status.textContent = chosen.length + ' selected' + (chosen.length < 3 ? ' · Choose at least three lessons.' : '')
        lessons.querySelector('[data-more-lessons]').hidden = add.hidden = !available.childElementCount
        for (const row of rows) {
            const enabled = row.parentElement === selected
            checkbox(row).checked = enabled
            row.querySelector('select').disabled = !enabled
            move(row, -1).disabled = !row.previousElementSibling
            move(row, 1).disabled = !row.nextElementSibling
        }
    }

    function reset() {
        available.append(...rows)
        for (const id of (order.value || '1,5,9').split(',')) {
            const row = rows.find(item => number(item) === id)
            if (row) selected.append(row)
        }
        updateOrder()
    }

    lessons.addEventListener('change', event => {
        if (!event.target.matches('input[type=checkbox]')) return
        const row = event.target.closest('[data-number]')
        const next = row.nextElementSibling || row.previousElementSibling
        if (event.target.checked) {
            selected.append(row)
        } else {
            const after = [...available.children].find(item => Number(number(item)) > Number(number(row)))
            available.insertBefore(row, after || null)
        }
        updateOrder()
        if (next && !checkbox(next).disabled) checkbox(next).focus()
        else status.focus()
    })

    lessons.addEventListener('click', event => {
        const button = event.target.closest('[data-move]')
        if (!button) return
        const row = button.closest('[data-number]')
        const delta = Number(button.dataset.move)
        if (delta < 0) row.previousElementSibling.before(row)
        else row.nextElementSibling.after(row)
        updateOrder()
        status.textContent += ' · ' + row.querySelector('.vigil-title span').firstChild.textContent +
            ' moved to position ' + ([...selected.children].indexOf(row) + 1) + '.'
        const target = button.disabled ? move(row, -delta) : button
        target.focus()
        target.scrollIntoView({block: 'nearest'})
    })

    function valid() {
        if (selected.childElementCount >= 3) return true
        lessons.closest('details').open = true
        status.focus()
        return false
    }

    function allow(name, accepted) {
        const field = find(name)
        for (const option of field.options) option.disabled = !accepted(option.value)
        if (field.selectedOptions[0].disabled) field.selectedIndex = 0
        return field.value
    }

    function refresh(current, show) {
        const leader = current['special.vigil_leader']
        const bishop = leader === 'bishop'
        const priest = bishop || leader === 'priest'
        const authorized = leader === 'authorized'
        show('vigil_reserved', authorized)
        show('vigil_blessing', priest)
        show('studs', current['special.mark'] === 'yes')
        show('alternate', order.value.split(',').includes('12'))
        form.querySelector('[data-authorization]').hidden = !authorized
        form.querySelector('[data-vigil-limits]').hidden = priest || authorized
        const initiation = allow('initiation', value =>
            value === 'renewal' || bishop || (value === 'baptism' && (priest || authorized)))
        const baptism = initiation === 'baptism' || initiation === 'combined'
        const layingOn = initiation === 'confirmation' || initiation === 'combined'
        show('candidates', baptism)
        show('signing', baptism)
        show('reception', layingOn)
        show('reaffirmation', layingOn)
        show('confirmation', layingOn)
        allow('confirmation', value => value !== 'none' ||
            current['special.reception'] === 'yes' || current['special.reaffirmation'] === 'yes')
    }
    return {reset, valid, refresh}
}
