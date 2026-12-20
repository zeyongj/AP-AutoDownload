"""Match visible names against a snapshot without putting names into the site."""
from hashlib import sha256
from payroll import _words


def held(mail, pages, policy):
    targets = set(policy['keys'])
    if not targets:
        return False
    sources = [*mail['headers'].values(), mail['body'], *mail['names'],
               *(p['text'] for p in pages)]
    if thread := mail.get('thread'):
        sources.extend([*thread['headers'].values(), thread['body']])
    for letter in (mail,mail.get('thread') or {}):
        sources.extend(p['text'] for p in letter.get('rich',{}).get('pages',[]))
        if letter.get('richText'):
            sources.append(letter['richText'])
    for source in sources:
        tokens = _words(source)
        for size in policy['sizes']:
            for start in range(len(tokens) - size + 1):
                phrase = ' '.join(tokens[start:start+size])
                if sha256((policy['salt']+'|'+phrase).encode()).hexdigest() in targets:
                    return True
    return False
