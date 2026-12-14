# app/parent.py -- the parent unit: play what the child sends, and raise an alarm if the link is lost.
#
# Idle: no I2S, speaker amplifier off; the unit only listens on the network and sends a HELLO every
# second. When audio arrives it waits for a few frames (jitter buffer), switches the speaker on and
# plays; when the stream ends (END packet, or silence on the network) it switches the speaker off again.
# If no packet from the child arrives for link_timeout_ms the alarm beeps every alarm_period_ms.
import time

import version
from helpers import bootinfo, log, watchdog
from net import proto
from ui.hud import NullHud, volume_actions

SILENCE = bytes(640)
QUEUE_MAX = 200           # 4 s
HELLO_MS = 1000
UNDERRUN_STOP_MS = 600


def run(cfg, audio, net, hud=None):
    hud = hud or NullHud()
    sc = cfg["parent"]
    verbose = sc["verbose"]
    jitter = sc["jitter_frames"]
    link_timeout = sc["link_timeout_ms"]
    alarm_period = sc["alarm_period_ms"]
    my_version = version.full()
    peer_restart = None              # the child unit's restart code, as last reported
    gain = None                      # the audio object decides (automatic gain or fixed gain)
    child = net.child_addr

    queue = []
    end_flag = False
    playing = False
    speaker = False                  # playing with the speaker (False: sound switched off, the bell only)
    drop_stream = False              # the alert was dismissed: ignore the rest of that stream, until the next event
    expected = None
    lost = 0
    underruns = 0
    played = 0
    link_up = False
    last_hb = None
    child_state = None
    now = time.ticks_ms()
    last_hello = now - HELLO_MS
    last_alarm = now - alarm_period
    last_audio_rx = now
    last_status = now
    last_min = now
    hseq = 0
    cseq = 0
    test_seen = False
    stream_test = False
    t_start = now
    prev_loop = now                  # for the longest pause between two passes of the loop (a screen redraw blocks it)
    gap_max = 0

    def _act_test(seconds):
        nonlocal cseq
        cseq += 1
        return net.send(proto.pack_cmd(cseq, proto.CMD_LIVE, seconds), child)

    sens_known = 3

    def _sens_step():
        nonlocal cseq, sens_known
        sens_known = sens_known % 5 + 1
        cseq += 1
        net.send(proto.pack_cmd(cseq, proto.CMD_SENS, sens_known), child)
        return sens_known

    clips_known = None                              # None: an older child that does not report it

    def _clips_step():
        nonlocal cseq, clips_known
        if clips_known is None:
            return None
        clips_known = 0 if clips_known == 1 else 1
        cseq += 1
        net.send(proto.pack_cmd(cseq, proto.CMD_CLIPS, clips_known), child)
        return clips_known

    hud.set_actions(test_live=_act_test, clips_step=_clips_step, get_clips=lambda: clips_known, alarm_preview=lambda: None if hud.sound_muted() else audio.beep(),
                    unmute_beep=lambda: audio.beep(n=1),
                    sens_step=_sens_step, get_sens=lambda: sens_known,
                    get_floor=lambda: None if child_state is None else child_state[1],      # the child's room floor (dB), for the live test's target
                    **volume_actions(audio))

    audio.close()
    print("[parent] waiting for the child")
    try:
        while True:
            watchdog.feed()
            now = time.ticks_ms()
            gap = time.ticks_diff(now, prev_loop)
            prev_loop = now
            if gap > gap_max:
                gap_max = gap
            hud.tick(now)
            bootinfo.stable_check(now)             # after a minute of running, a crash loop is over
            net.ensure(link_up)

            # ---- receive everything that is waiting ----
            for _ in range(10):
                r = net.recv()
                if r is None:
                    break
                info = proto.parse(r[0])
                if info is None:
                    continue
                ptype, flags, seq, body = info
                last_hb = now
                if not link_up:
                    link_up = True
                    print("[parent] link up")
                    log.write("parent", "link up")
                    hud.on_link(True)
                if ptype == proto.T_HB:
                    child_state = proto.parse_hb(body)
                    if child_state is not None:
                        hud.on_peer_status(child_state[2], child_state[3])
                        hud.on_peer_version(proto.parse_hb_version(body))
                        rc = proto.parse_hb_restart(body)
                        hud.on_peer_restart(rc)
                        if rc != peer_restart:
                            peer_restart = rc
                            if rc:
                                print("[parent] the child unit restarted by itself (crashes in a row: %d)" % (rc - 1))
                                log.write("parent", "child restarted by itself,crashes=%d" % (rc - 1))
                        if child_state[4]:
                            sens_known = child_state[4]
                        ck = proto.parse_hb_clips(body)
                        if ck is not None:
                            clips_known = ck
                elif ptype == proto.T_AUDIO:
                    last_audio_rx = now
                    if drop_stream:
                        continue                         # the rest of a dismissed alert: not played
                    if flags & proto.F_TEST:
                        test_seen = True
                    if expected is not None:
                        gap = (seq - expected) & 0xFFFFFFFF
                        if gap >= 0x80000000:
                            continue                     # old or duplicate packet
                        if 0 < gap <= 5:
                            queue.extend([SILENCE] * gap)
                            lost += gap
                        elif gap > 5:
                            lost += gap
                            queue.append(SILENCE)
                    expected = (seq + 1) & 0xFFFFFFFF
                    queue.append(body)
                    if len(queue) > QUEUE_MAX:
                        del queue[:len(queue) - QUEUE_MAX]
                elif ptype == proto.T_END:
                    last_audio_rx = now
                    if drop_stream:
                        drop_stream = False              # the dismissed alert is over: the next one plays again
                        continue
                    expected = (seq + 1) & 0xFFFFFFFF
                    end_flag = True

            # ---- say hello ----
            if time.ticks_diff(now, last_hello) >= HELLO_MS:
                last_hello = now
                hseq += 1
                bpct, bchg = hud.battery_info(now)
                net.send(proto.pack_hello(hseq, bpct, bchg, my_version), child)

            # ---- playback ----
            if not playing and queue and (len(queue) >= jitter or end_flag):
                speaker = not hud.sound_muted()
                if speaker:
                    audio.open_tx()
                    audio.write_silence()
                    audio.write_silence()
                    audio.set_pa(True)
                playing = True
                last_audio_rx = now
                stream_test = test_seen
                test_seen = False
                if not stream_test:
                    hud.on_alert_start()
                if verbose:
                    print("[parent] playing%s (%d frames buffered)" % (" LIVE TEST" if stream_test else "", len(queue)))
            if playing:
                if not stream_test and hud.alert_dismissed():
                    # BOOT on the bell screen: the voice stops now and the rest of this stream is dropped
                    if speaker:
                        audio.set_pa(False)
                        audio.close()
                    speaker = False
                    playing = False
                    drop_stream = not end_flag           # the child is still talking: ignore it until its END
                    del queue[:]
                    end_flag = False
                    expected = None
                    hud.on_alert_end()
                    log.write("parent", "alert dismissed: voice stopped")
                    if verbose:
                        print("[parent] alert dismissed: voice stopped")
                    continue
                if speaker and hud.sound_muted():        # switched off while it plays: the bell stays, the voice goes
                    audio.set_pa(False)
                    audio.close()
                    speaker = False
                if queue:
                    frame_payload = queue.pop(0)
                    if stream_test:
                        hud.on_test_audio(proto.level_db(frame_payload))
                    if speaker:
                        audio.write_payload(frame_payload, gain)
                    else:
                        time.sleep_ms(1)                 # no speaker: nothing to keep in step with. Take the frames as they come, so a slow
                                                         # screen (an LVGL redraw takes 100+ ms) cannot make the queue overflow and the live
                                                         # test count too few of them
                    played += 1
                elif end_flag or time.ticks_diff(now, last_audio_rx) > UNDERRUN_STOP_MS:
                    if speaker:
                        for _ in range(3):
                            audio.write_silence()
                        audio.set_pa(False)
                        audio.close()
                    speaker = False
                    playing = False
                    end_flag = False
                    expected = None
                    if stream_test:
                        hud.on_test_end()
                    else:
                        hud.on_alert_end()
                    stream_test = False
                    log.write("parent", "stream finished,played=%d,lost=%d,underruns=%d" % (played, lost, underruns))
                    if verbose:
                        print("[parent] stream finished (played=%d lost=%d underruns=%d)" % (
                            played, lost, underruns))
                else:
                    if speaker:
                        audio.write_silence()           # waiting for the next packet
                        underruns += 1                  # (only a speaker can run dry)
                    else:
                        time.sleep_ms(5)
                continue

            # ---- idle: link supervision ----
            if drop_stream and time.ticks_diff(now, last_audio_rx) > UNDERRUN_STOP_MS:
                drop_stream = False                      # the dismissed stream went quiet without an END
            if link_up and last_hb is not None and time.ticks_diff(now, last_hb) > link_timeout:
                link_up = False
                print("[parent] LINK LOST")
                log.write("parent", "LINK LOST")
                hud.on_link(False)
                last_alarm = now - alarm_period          # alarm right away
            if not link_up and (last_hb is not None or sc["alarm_before_first_link"]):
                if time.ticks_diff(now, last_alarm) >= alarm_period and not hud.muted(now):
                    last_alarm = now
                    print("[parent] ALARM: no signal from the child")
                    log.write("parent", "alarm")
                    audio.beep(abort=hud.silence_requested)      # a BOOT press during the beeps stops them at once

            if time.ticks_diff(now, last_min) >= 60000:
                last_min = now
                bpct, bext = hud.battery_info(now)
                log.write("parent", "minute,link=%d,batt=%s,ext=%d,played=%d,lost=%d" % (
                    1 if link_up else 0, "?" if bpct is None else bpct, 1 if bext else 0, played, lost))

            if verbose and time.ticks_diff(now, last_status) >= 10000:
                last_status = now
                ms = "-" if child_state is None else ("gate %s, floor %.1f" % (
                    "OPEN" if child_state[0] else "closed", child_state[1]))
                rs = net.rssi() if hasattr(net, "rssi") else None
                print("[parent] %4ds link=%s child: %s  played=%d lost=%d  loop<=%d ms%s" % (
                    time.ticks_diff(now, t_start) // 1000, "up" if link_up else "DOWN", ms, played, lost, gap_max,
                    "" if rs is None else ", wifi %d dBm" % rs))
                gap_max = 0

            time.sleep_ms(5)
    finally:
        audio.set_pa(False)
        audio.close()
