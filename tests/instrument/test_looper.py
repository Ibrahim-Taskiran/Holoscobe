from handcontrol.instrument.events import AllOff, Bend, NoteOn
from handcontrol.instrument.looper import NoteLoop
from handcontrol.instrument.synth import GuitarSynth


def test_repeats_notes_and_bends_with_the_original_rest_and_strum_delay():
    loop = NoteLoop()
    loop.record(1000)
    loop.capture(Bend(4, 0.5, 1005), 1005)  # a note from before recording
    loop.capture(NoteOn(0, 64, 0.8, 5, 1020, 7), 1020)
    loop.capture(Bend(5, 1.5, 1040), 1040)
    loop.play(1100)
    sent = []
    loop.tick(1119, sent.append)
    assert not sent
    for now in (1120, 1140, 1200, 1220, 1240):
        loop.tick(now, sent.append)
    assert [type(event) for event in sent] == [NoteOn, Bend, NoteOn, Bend]
    for note, bend in ((sent[0], sent[1]), (sent[2], sent[3])):
        assert (note.midi, note.velocity, note.delay_ms) == (64, 0.8, 7)
        assert note.string < 0 and note.note_id == bend.voice < 0 and bend.semitones == 1.5
    loop.tick(6001, sent.append)
    assert len(sent) == 4  # no burst of missed notes
    loop.clear()
    loop.tick(6020, sent.append)
    assert loop.state == "empty" and len(sent) == 4


def test_empty_recording_and_duration_limit():
    loop = NoteLoop()
    loop.record(0)
    loop.play(100)
    assert loop.state == "empty"
    loop.record(200)
    loop.capture(NoteOn(1, 60, 1, 10, 300), 300)
    loop.tick(60_200, lambda _: None)
    assert loop.state == "ready"


def test_stopping_loop_preserves_live_sounding_and_scheduled_notes():
    synth = GuitarSynth()
    synth.note_on(60, 1, 1, string=0)
    synth.note_on(60, 1, -6, string=-1)
    synth.render(128)
    synth.note_on(65, 1, 2, string=1, delay_samples=256)
    synth.note_on(65, 1, -7, string=-2, delay_samples=256)
    synth.handle(AllOff(loop_only=True))
    synth.render(2048)
    assert synth.active_voices == 2
    synth.handle(AllOff())
    synth.render(2048)
    assert synth.active_voices == 0
