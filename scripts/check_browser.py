#!/usr/bin/env python3
"""Regression checks for the public website. Requires Playwright and a running preview."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
parser=argparse.ArgumentParser(description='Check responsive layout and interactive behavior with Playwright.')
parser.add_argument('--url',default='http://127.0.0.1:8765')
parser.add_argument('--browser-executable',default=None)
parser.add_argument('--screenshots',type=Path,default=None)
args=parser.parse_args()
BASE=args.url.rstrip('/')
OUT=args.screenshots
if OUT: OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True, executable_path=args.browser_executable)
    page=browser.new_page(viewport={'width':1440,'height':1100},device_scale_factor=1)
    failures=[]
    page.emulate_media(reduced_motion='reduce')
    page.on('pageerror',lambda error:failures.append(f'{page.url}: {error}'))
    for width in [1440,1024,768,600,390,320]:
        page.set_viewport_size({'width':width,'height':1000})
        for name in ['index.html','publications.html','project.html','poster.html','presentation.html','hobby.html','link.html','resume.html']:
            page.goto(BASE+'/'+name,wait_until='load')
            page.evaluate('document.fonts.ready.then(() => true)')
            assert page.locator('h1').count()==1,(name,'h1')
            overflow=page.evaluate('document.documentElement.scrollWidth > window.innerWidth')
            if overflow: failures.append(f'{name} overflows at {width}px')
            page.locator('img').evaluate_all('(imgs)=>imgs.forEach(i=>i.loading="eager")')
            page.wait_for_function('Array.from(document.images).every(i=>i.complete)')
            broken=page.locator('img').evaluate_all('(imgs)=>imgs.filter(i=>!i.complete||!i.naturalWidth).map(i=>i.src)')
            if broken: failures.append(f'{name}: {broken}')
            if OUT and width in [1440,390] and name in ['index.html','publications.html','project.html','poster.html','hobby.html']:
                page.screenshot(path=str(OUT/f'{name[:-5]}-{width}.png'),full_page=True)
        print('Layout checked:',width,flush=True)
    page.set_viewport_size({'width':390,'height':844})
    page.goto(BASE+'/index.html',wait_until='load')
    assert page.locator('.news-year-group p:visible').count()==6
    assert page.locator('.bond-light').evaluate('(el)=>getComputedStyle(el).display')=='none'
    gallery=page.locator('.paper-art')
    assert gallery.count()==4
    for art in gallery.all():
        art.click()
        assert page.locator('.paper-view').is_visible()
        assert page.locator('.paper-stage img').get_attribute('src')==art.get_attribute('href')
        assert page.locator('#paper-title a').inner_text()
        page.keyboard.press('Escape')
        assert not page.locator('.paper-view').is_visible()
    print('Publication gallery checked',flush=True)
    years=page.locator('.news-year-group').evaluate_all('(groups)=>groups.map(g=>g.dataset.year)')
    for year in years+['all','recent']:
        page.locator(f'button[data-year="{year}"]').click()
        if year not in ['all','recent']:
            assert page.locator('.news-year-group:not(.hidden)').count()==1
            assert page.locator('.news-year-group:not(.hidden)').get_attribute('data-year')==year
        print('News filter checked:',year,flush=True)
    page.evaluate('window.scrollTo(0,0)')
    page.locator('#nav-toggle').click()
    assert page.locator('#nav-toggle').get_attribute('aria-expanded')=='true'
    page.keyboard.press('Escape')
    assert page.locator('#nav-toggle').get_attribute('aria-expanded')=='false'
    assert page.locator('#nav-toggle').evaluate('(el)=>document.activeElement===el')
    page.locator('#nav-toggle').click()
    page.get_by_role('link',name='Projects',exact=True).click()
    assert page.url.endswith('project.html')
    assert page.locator('#nav-toggle').get_attribute('aria-expanded')=='false'
    print('Mobile navigation checked',flush=True)
    assert page.locator('.project-card img, .project-card figure').count()==0
    projects=page.locator('.project-card details')
    assert projects.count()>=8
    for project in projects.all():
        project.locator('summary').focus()
        page.keyboard.press('Enter')
        assert project.locator('.project-body').is_visible()
        assert page.locator('.project-card details[open]').count()==1
    page.locator('.project-card details[open] summary').click()
    page.goto(BASE+'/project.html#enzyme-design')
    assert page.locator('#enzyme-design .project-body').is_visible()
    print('Research disclosures and project links checked',flush=True)
    page.locator('#theme-toggle').click()
    expected=page.locator('html').get_attribute('data-theme')
    page.reload(wait_until='load')
    assert page.locator('html').get_attribute('data-theme')==expected
    page.set_viewport_size({'width':1440,'height':1000})
    page.goto(BASE+'/index.html',wait_until='load')
    page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
    if OUT: page.screenshot(path=str(OUT/'index-dark.png'),full_page=True)
    print('Theme persistence checked',flush=True)
    assert page.locator('.intro-text').evaluate('(el)=>getComputedStyle(el).animationName')=='none'
    page.locator('.career-details summary').click()
    assert page.locator('.career-content').evaluate('(el)=>getComputedStyle(el).animationName')=='none'
    assert page.locator('.nav-links a.active').evaluate('(el)=>getComputedStyle(el,"::after").transitionDuration')=='0s'
    print('Reduced motion checked',flush=True)
    context=browser.new_context(java_script_enabled=False,viewport={'width':390,'height':844})
    fallback=context.new_page();fallback.goto(BASE+'/index.html',wait_until='load')
    assert fallback.get_by_role('link',name='Publications',exact=True).is_visible()
    assert fallback.locator('.news-year-group p:visible').count()>6
    print('No-JavaScript access checked',flush=True)
    context.close()
    normal=browser.new_context(reduced_motion='no-preference',color_scheme='light')
    normal_page=normal.new_page()
    normal_page.goto(BASE+'/index.html',wait_until='load')
    assert normal_page.locator('.intro-text').evaluate('(el)=>getComputedStyle(el).animationName')=='none'
    assert normal_page.locator('html').get_attribute('data-theme')=='light'
    assert normal_page.locator('.bond-light').evaluate('(el)=>getComputedStyle(el).animationName')=='signal'
    normal_page.locator('.paper-art').first.click()
    normal_page.keyboard.press('ArrowLeft')
    assert normal_page.locator('.paper-position').inner_text()=='4 / 4'
    normal_page.get_by_role('button',name='Next graphic').click()
    assert normal_page.locator('.paper-position').inner_text()=='1 / 4'
    normal_page.keyboard.press('ArrowRight')
    assert normal_page.locator('.paper-stage img').get_attribute('src')==normal_page.locator('.paper-art').nth(1).get_attribute('href')
    normal_page.get_by_role('button',name='Close graphic').click()
    print('Animated gallery controls and reduced-motion alternative checked',flush=True)
    # Both CV actions and the inline viewer should always serve the same PDF.
    cv_url=normal_page.locator('.intro-text .button-primary').evaluate('(a)=>a.href')
    normal_page.locator('.career-details summary').click()
    assert normal_page.locator('.career-content').is_visible()
    normal_page.locator('.site-nav a[href="resume.html"]').click()
    normal_page.wait_for_url('**/resume.html')
    assert normal_page.locator('.resume-embed').evaluate('(el)=>el.src')==cv_url
    assert normal_page.locator('.resume-section a[download]').evaluate('(a)=>a.href')==cv_url
    assert normal_page.locator('.resume-section .button-primary').evaluate('(a)=>a.href')==cv_url
    response=normal_page.request.get(cv_url)
    assert response.ok and response.body().startswith(b'%PDF-')
    print('Career details, page navigation and CV actions checked',flush=True)
    normal.close()
    blocked=browser.new_context(color_scheme='dark')
    blocked.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Blocked','SecurityError')}})")
    blocked_page=blocked.new_page()
    blocked_page.goto(BASE+'/index.html',wait_until='load')
    assert blocked_page.locator('html').get_attribute('data-theme')=='light'
    blocked_page.locator('#theme-toggle').click()
    assert blocked_page.locator('html').get_attribute('data-theme')=='dark'
    assert blocked_page.locator('.news-year-group p:visible').count()==6
    print('System theme, normal motion, and blocked-storage fallback checked',flush=True)
    # Confirm that an OS-level dark preference does not override the site default.
    assert blocked_page.locator('#email-address').get_attribute('href')=='mailto:rzhu16@uchicago.edu'
    blocked_page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async(value)=>{window.copiedEmail=value}}})")
    blocked_page.locator('#copy-email').click()
    assert blocked_page.evaluate('window.copiedEmail')=='rzhu16@uchicago.edu'
    assert blocked_page.locator('#email-status').inner_text()=='Email address copied.'
    blocked_page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw new Error('denied')}}})")
    blocked_page.locator('#copy-email').click()
    assert blocked_page.evaluate('window.getSelection().toString()')=='rzhu16@uchicago.edu'
    assert 'Address selected' in blocked_page.locator('#email-status').inner_text()
    portrait=blocked_page.locator('.intro-photo img')
    ratio=portrait.evaluate('(im)=>({natural:im.naturalWidth/im.naturalHeight,rendered:im.getBoundingClientRect().width/im.getBoundingClientRect().height,fit:getComputedStyle(im).objectFit,radius:getComputedStyle(im).borderRadius})')
    assert abs(ratio['natural']-ratio['rendered'])<0.01,ratio
    assert ratio['fit']=='contain' and ratio['radius']=='0px',ratio
    print('Default light theme, email-copy paths, and uncropped portrait checked',flush=True)
    blocked.close()
    browser.close()
    assert not failures,failures
    print('PASS: all layout and interaction checks')
