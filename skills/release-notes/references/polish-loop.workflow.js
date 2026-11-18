export const meta = {
  name: 'release-notes-audio-polish',
  description: 'N rounds of 3 picky critics + 1 editor improving the tour music bed, with machine ears (4 agents per round)',
  phases: [
    { title: 'Round 1' }, { title: 'Round 2' }, { title: 'Round 3' }, { title: 'Round 4' }, { title: 'Round 5' },
  ],
}

// args: { work: '/abs/.release-notes', rounds: 5 }. The brief is <work>/BRIEF.md, the bed <work>/bed.py.
const W = args.work
const ROUNDS = args.rounds || 5
const DIR = `${W}/renders`
const SK = args.skill  // absolute path to this skill's scripts/ dir
const PY = args.python || 'python3'
const CRITICS = [
  { key: 'engineer', who: `a picky mix and mastering engineer who has mixed R&B, funk and jazz-funk records for 20 years. You care about tonal balance, low-end clarity (kick vs bass), the clean jazz guitar's tone (round neck-pickup warmth, no fizz, no plastic pluck), the chorus melody sitting clearly on top without being loud, transient shape, masking, stereo image, reverb tails, harshness at 2-5 kHz, and how the UI click ticks sit against the bed. You hate cheap-sounding synthesis: aliasing, static sine tones, zipper noise, clicks at note edges, pumping.` },
  { key: 'arranger', who: `a jazz-funk guitarist and arranger obsessed with the reference band's sound named in the brief. You care about the pocket (16th-note muted guitar comping, ghost notes, kick/bass interlock, laid-back backbeat), real jazz-guitar voicings (9ths, 13ths, drop-2 shapes, chromatic approach chords), and above all a song form where the brief's hook works as a real, repeated chorus hook: accurate shape and rhythm per the brief, clearly on top, coming back 3-4 times with verses calmer than choruses. You push for creativity within "simple background music".` },
  { key: 'annoyance', who: `a ruthless "would I mute this?" listener and minimalist. You care about fatigue: a chorus hook that repeats so often it becomes grating, busy 16th guitar or hats, shrill or cheesy timbres (elevator jazz, toy sounds, cheap MIDI guitar), anything that grabs attention from the video, a jarring first second (sound is on by default), and clicks that get irritating after the tenth one. You push for fewer elements done well, and you veto ideas that make it busier.` },
]

const SCORE = { type: 'number', description: '1-10, how close the current render is to "subtle jazz-guitar funk background music with a clear, repeated chorus hook that nobody would mute"' }
const CRITIQUE = {
  type: 'object',
  properties: {
    score: SCORE,
    confidence: { type: 'string', description: 'how sure you are, given you cannot listen' },
    listen_summary: { type: 'string', description: 'key listen.py numbers you saw: motif hits (exact/near, where), CLAP good-bad mean, ref-sim, stem balance' },
    problems: { type: 'array', items: { type: 'object', properties: {
      priority: { type: 'number', description: '1 = most important' },
      problem: { type: 'string' },
      evidence: { type: 'string', description: 'code lines, run.sh/listen.py numbers or image observations' },
      fix: { type: 'string', description: 'concrete change to music.py: what to change, with numbers' },
    }, required: ['priority', 'problem', 'evidence', 'fix'] } },
    keep: { type: 'array', items: { type: 'string' }, description: 'things that work and must not be lost' },
  },
  required: ['score', 'confidence', 'listen_summary', 'problems', 'keep'],
}
const EDIT = {
  type: 'object',
  properties: {
    applied: { type: 'array', items: { type: 'string' } },
    skipped: { type: 'array', items: { type: 'object', properties: { item: { type: 'string' }, why: { type: 'string' } }, required: ['item', 'why'] } },
    metrics: { type: 'string', description: 'key lines from run.sh after your edits (LUFS, true peak, clicks)' },
    motif_exact: { type: 'number', description: 'listen.py exact motif hits after your edits' },
    motif_near: { type: 'number', description: 'listen.py near motif hits after your edits' },
    clap_good_minus_bad: { type: 'number', description: 'listen.py MEAN good-bad after your edits' },
    ref_sim: { type: 'number', description: 'listen.py similarity to the reference instrumental after your edits' },
    score_guess: SCORE,
  },
  required: ['applied', 'skipped', 'metrics', 'motif_exact', 'motif_near', 'clap_good_minus_bad', 'ref_sim', 'score_guess'],
}

const history = []
for (let r = 1; r <= ROUNDS; r++) {
  const title = `Round ${r}`
  phase(title)
  const prev = `${DIR}/r${r - 1}`
  const past = history.length ? `\nEarlier rounds of THIS loop (read their CHANGES.md under ${DIR}/ for detail):\n${history.join('\n')}\n` : ''
  const scratch = (key) => `${W}/scratch/r${r}-${key}`
  const critiques = (await parallel(CRITICS.map((c) => () => agent(
    `You are ${c.who}\n\nRead ${W}/BRIEF.md first, especially "Goal". Then review the current track:\n1. Read ${W}/bed.py in full.\n2. You MUST render and listen with the tools: run \`${SK}/render.sh ${W}/bed.py ${scratch(c.key)} ${W}/tour.json\`, then \`${PY} ${SK}/listen.py ${scratch(c.key)} ${W}/tour.json\` (full mode, not --fast). Read the PNG images both tools write (spectrograms, listen_pitch, listen_chroma, listen_loudness).\n3. Compare with the previous render in ${prev} (its listen output can be regenerated the same way if missing).\n${past}\nDo NOT edit ${W}/bed.py. To test an idea, copy it into ${scratch(c.key)}-try/ and run both tools on the copy; extra analysis scripts of your own are welcome.\n\nReturn your critique: the 3-6 changes that would most improve it from your point of view, most important first, each with a concrete fix (numbers, notes, timings, bars). Ground claims in the tool output. Also list what must be kept. Round ${r} of ${ROUNDS}: ${r >= 4 ? 'late rounds favour refinement and removing problems over big new ideas.' : 'bigger structural changes (song form, tempo, guitar parts) are welcome.'}`,
    { label: `${c.key} r${r}`, phase: title, schema: CRITIQUE },
  )))).filter(Boolean)

  const notes = critiques.map((c, k) => `### ${CRITICS[k] ? CRITICS[k].key : 'critic'} (score ${c.score}, ${c.confidence})\nTool readings: ${c.listen_summary}\n` +
    c.problems.map((p) => `${p.priority}. ${p.problem}\n   evidence: ${p.evidence}\n   fix: ${p.fix}`).join('\n') +
    `\nKeep: ${c.keep.join('; ')}`).join('\n\n')

  const edit = await agent(
    `You are the producer who owns the track. Read ${W}/BRIEF.md (especially "Goal"), then ${W}/bed.py.\n${past}\nThree picky critics reviewed the current render this round:\n\n${notes}\n\nYour job:\n1. Save the current file first: mkdir -p ${DIR}/r${r} && cp ${W}/bed.py ${DIR}/r${r}/music_before.py\n2. Decide which notes to act on. Where critics conflict, the annoyance critic's veto on busyness wins, except on the chorus goal (the owner explicitly wants the line as a repeated chorus); there the arranger leads. Prefer a few well-executed changes over many half-done ones.\n3. Edit ${W}/bed.py in place. Keep it runnable as \`python music.py <seconds> <out_dir>\` writing music.wav and click.wav, keep CLICK_GAIN and MUSIC_GAIN at the top.\n4. Render and listen: \`${SK}/render.sh ${W}/bed.py ${DIR}/r${r} ${W}/tour.json\` then \`${PY} ${SK}/listen.py ${DIR}/r${r} ${W}/tour.json\`. Read the images. Fix anything that broke (loudness -20 ±1 LUFS, true peak < -2 dBFS, render under ~60 s, no errors). If the motif hits or the CLAP good-bad got clearly worse than the previous round, find out why and fix or revert that part. Iterate until it renders cleanly.\n5. Copy the final file to ${DIR}/r${r}/music.py and write ${DIR}/r${r}/CHANGES.md (short: what changed and why, what was skipped and why, the key run.sh and listen.py numbers).\nReturn what you applied, what you skipped, the metrics, the listen.py numbers, and your honest score.`,
    { label: `editor r${r}`, phase: title, schema: EDIT },
  )
  const scores = critiques.map((c) => c.score).join('/')
  const nums = edit ? `motif ${edit.motif_exact} exact/${edit.motif_near} near, CLAP ${edit.clap_good_minus_bad}, ref ${edit.ref_sim}` : 'editor failed'
  history.push(`- Round ${r}: critic scores ${scores}; after edit: ${nums}; editor applied: ${edit ? edit.applied.join('; ') : 'nothing'}`)
  log(`Round ${r}: critics ${scores} → ${nums}, editor guess ${edit ? edit.score_guess : '?'}`)
}
return { history }
