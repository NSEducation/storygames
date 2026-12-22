"""Common WWI painting checks for touch, keyboard, zoom and motion."""
from milling_choices import changes, frame


def picture_controls(page, phone):
    find, run = page.locator, page.evaluate
    width = page.viewport_size['width']

    def press(button):
        if isinstance(button, str):
            button = find(button).first
        button.evaluate("b=>b.scrollIntoView({block:'center',behavior:'instant'})")
        button.tap() if phone else button.press('Enter')

    def choose(step):
        if run('STORY[current].next') == step:
            press('#sheet button.primary:has-text("Keep reading")')
        else:
            choices = run('STORY[current].c.map(row=>row[1])')
            press(find('#sheet button.choice').nth(choices.index(step)))
        assert run('Number(current)') == step

    def undo(step):
        press('#undo')
        assert run('Number(current)') == step

    def motion(element, moves):
        element.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
        page.evaluate("document.fonts.ready.then(()=>true)")
        page.wait_for_timeout(400)
        first = frame(element)
        page.wait_for_timeout(760)
        delta = changes(first, frame(element))
        assert (delta > 5 if moves else delta == 0), (width, moves, delta)

    def toggle():
        if not find('#motionBtn').is_visible():
            press('#menuBtn')
        press('#motionBtn')

    def check_notes(element, expected):
        element.evaluate("s=>s.scrollIntoView({block:'center', behavior:'instant'})")
        page.mouse.move(1, 1)
        points = element.evaluate("""s=>[...s.querySelectorAll('[data-tip]')].map(t=>{
            const r=t.getBoundingClientRect();
            for(const i of [5,4,6,3,7,2,8])for(const j of [5,4,6,3,7,2,8]){
                const x=Math.round(r.x+i*r.width/10),y=Math.round(r.y+j*r.height/10);
                if(t.contains(document.elementFromPoint(x,y)))return [t.dataset.tip,x,y];
            }
            throw Error(t.dataset.tip);
        })""")
        assert {t.split('|')[0] for t, x, y in points} == expected, points
        for text, x, y in points:
            name, _, note = text.partition('|')
            page.touchscreen.tap(x, y) if phone else page.mouse.move(x, y)
            assert find('#looktip').is_visible(), name
            assert find('#looktip strong').inner_text() == name
            if note:
                assert find('#looktip span').inner_text() == note
            page.touchscreen.tap(x, y) if phone else page.mouse.move(1, 1)
        return [text for text, _, _ in points]

    def zoom_and_motion(art, notes):
        press('.folio-open')
        assert find('.folio-text p').inner_text() == art.get_attribute('aria-label')
        assert find('.folio-level').inner_text() == '100%'
        motion(find('.folio-canvas'), False)
        for text in dict.fromkeys(notes):
            press(find('.folio-picks').get_by_text(text.split('|')[0], exact=True))
            assert find('.folio-text p').inner_text() == text.replace('|', ' — '), text
            assert find('.folio-level').inner_text() == ('250%' if phone else '150%')
            assert find('.folio-canvas').evaluate("""b=>{
                const r=b.querySelector('.folio-hit').getBoundingClientRect();
                return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
            }"""), text
        press('.folio-fit')
        press('.folio-close')
        page.wait_for_function("document.activeElement.matches('.folio-open')")
        page.mouse.move(1, 1)
        toggle()
        motion(art, True)
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('motionBtn.disabled')
        motion(art, False)
        assert run('JSON.parse(localStorage.getItem(KEY_MOTION))') is True
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('!motionBtn.disabled')
        toggle()

    return press, choose, undo, motion, toggle, check_notes, zoom_and_motion
