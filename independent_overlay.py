"""Independent game overlay consumer. No new capture or input path."""
OVERLAY_KEYS=("show_overlay","overlay_tube","overlay_bar","overlay_fish","overlay_deadband","overlay_status")

def live_sample(engine,worker,foreground,now):
    if not engine or not worker or not worker.is_alive() or engine.stop.is_set():
        return None,"stopped"
    sample=engine.latest
    if not sample:return None,"waiting for live frame"
    if now-sample[4]>.4:return None,"stale frame"
    if foreground()!=sample[0]:return None,"game not focused"
    return sample,"live"

def render_game(app,sample,reason,overlay_factory):
    e=app.engine
    def hide():
        if app.overlay:app.overlay.hide()
        if e:e.overlay_live=False
    def state(msg):
        app.overlay_state.set("Overlay: "+msg)
        if getattr(app,"last_game_overlay_state",None)!=msg:
            app.last_game_overlay_state=msg
            app.write("GAME OVERLAY: "+msg)
    opts={k:bool(app.vars[k].get()) for k in OVERLAY_KEYS}
    if not opts["show_overlay"]:
        hide();state("off");return
    if app.overlay_failed:
        hide()
        # Preserve exact error text from the engine's contamination guard.
        state("blocked: "+str(getattr(app,"game_overlay_error","overlay error; retry with Show overlay")))
        return
    if not sample:
        hide();state(reason);return
    _,rect,r,action,_=sample
    if r["state"]!="mini":
        hide();state("waiting for minigame ("+str(r["state"])+")");return
    if not any(opts[k] for k in OVERLAY_KEYS[1:]):
        hide();state("all components disabled");return
    try:
        if app.overlay is None:app.overlay=overlay_factory()
        # Set the guard flag before showing any diagnostics on detector ROI.
        e.overlay_live=True
        count=app.overlay.draw(rect,r,r.get("control_deadband",e.cfg["deadband"]),action,opts)
        if not count:
            hide();state("no drawable components");return
        state("active / "+str(count)+" canvas items")
    except Exception as exc:
        app.game_overlay_error=str(exc)
        app.overlay_error(str(exc))
        hide();state("blocked: "+str(exc))
