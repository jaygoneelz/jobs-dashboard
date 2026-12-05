import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scrapers' / 'transferable'))
import update as TR
sys.path.insert(0, str(ROOT / 'scrapers' / 'eu'))
import scrape as EU
import importlib.util
spec = importlib.util.spec_from_file_location('eu_update', ROOT / 'scrapers' / 'eu' / 'update.py')
EUU = importlib.util.module_from_spec(spec); spec.loader.exec_module(EUU)


def test_transferable_classifies_media_titles():
    cases = {
        'Reporter': 'journalist', 'Business Reporter (Casual)': 'journalist', 'Sub Editor': 'editor',
        'News Picture Editor': 'editor', 'Newsletter Editor': 'editor', 'Press Officer': 'pr-comms',
        'Senior Account Executive | Healthcare Communications | London': 'pr-comms',
        'Associate, TMT Strategic Communications': 'pr-comms', 'Copywriter': 'content-writer',
        'Content Writer': 'content-writer', 'Social Media Executive': 'social-media',
        'Audience and Community Manager': 'social-media', 'Commercial Video Producer': 'broadcast',
        'Sport Video Editor': 'broadcast', 'Director, Public Affairs': 'research-policy', 'Policy Officer': 'research-policy',
    }
    got = {t: TR.family_of(t) for t in cases}
    assert got == cases


def test_existing_titles_unchanged():
    assert TR.family_of('Software Engineer') == 'software-dev'
    assert TR.family_of('Level Designer') == 'game-design'
    assert TR.family_of('Restaurant Manager') == 'hosp-mgmt'


def test_scaleup_and_eu_vocabulary_has_media():
    assert EU.classify('Sub Editor', '')[0] == 'Media & Communications'
    assert EU.classify('PR Account Executive', '')[0] == 'Media & Communications'


def test_eu_keeps_media_and_marketing_roles():
    assert EUU.in_scope({'Family': 'Media & Communications', 'Type': 'Media'})
    assert EUU.in_scope({'Family': 'Marketing & Content', 'Type': 'Tech (relocation)'})
    assert not EUU.in_scope({'Family': 'Finance & Credit', 'Type': 'Tech (relocation)'})


def test_media_vocabulary_does_not_steal_other_titles():
    assert EU.classify('Game Producer', '')[0] == 'Game Development'
    assert EU.classify('FinCrime Risk Manager (Correspondent Banking)', '')[0] == 'Legal, Risk & Compliance'
    assert EU.classify('Political Correspondent', '')[0] == 'Media & Communications'


def test_eu_local_language_media_titles():
    for t in ['Redacteur RTL Nieuws', 'Eindredacteur', 'Verslaggever Regio', 'Redakteur (m/w/d)', 'Pressesprecher', 'Tijdelijke Communicatieadviseur']:
        assert EU.classify(t, '')[0] == 'Media & Communications', t


def test_games_producer_titles_are_not_broadcast():
    assert TR.family_of('Assistant Producer (Submissions)') != 'broadcast'
    assert TR.family_of('Assistant Producer, News Video') == 'broadcast'
