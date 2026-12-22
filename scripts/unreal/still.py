# UnrealEditor-Cmd ... -ExecutePythonScript=still.py, UE_SCENES="gpc network": scene.json + OBJs -> level, sequence and path-traced render settings per diagram
import unreal as U, json, os
D = os.environ.get("UE_DIA") or os.path.expanduser("~/films/unreal/dia"); EAL, MEL, tools = U.EditorAssetLibrary, U.MaterialEditingLibrary, U.AssetToolsHelpers.get_asset_tools(); P = U.MaterialProperty; Z = U.Rotator(0, 0, 0)
lv = U.get_editor_subsystem(U.LevelEditorSubsystem); act = U.get_editor_subsystem(U.EditorActorSubsystem); samples = int(os.environ.get("UE_SAMPLES", "64"))
def fresh(path, cls, fac):
    if EAL.does_asset_exist(path): EAL.delete_asset(path)
    d, n = path.rsplit("/", 1); return tools.create_asset(n, d, cls, fac)
def material(path, a):
    m = fresh(path, U.Material, U.MaterialFactoryNew()); y = [0]
    def vec(c, k=1): y[0] += 150; e = MEL.create_material_expression(m, U.MaterialExpressionConstant3Vector, -500, y[0]); e.set_editor_property("constant", U.LinearColor(*[x * k for x in c], 1)); return e
    def num(v): y[0] += 150; e = MEL.create_material_expression(m, U.MaterialExpressionConstant, -500, y[0]); e.set_editor_property("r", v); return e
    put = lambda e, p: MEL.connect_material_property(e, "", p)
    if a["glass"]:
        m.set_editor_property("blend_mode", U.BlendMode.BLEND_TRANSLUCENT); m.set_editor_property("translucency_lighting_mode", U.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING); m.set_editor_property("refraction_method", U.RefractionMode.RM_INDEX_OF_REFRACTION)
        put(num(.0), P.MP_OPACITY); put(num(a["ior"]), P.MP_REFRACTION); put(num(.5), P.MP_SPECULAR)
        if a["dye"]: MEL.connect_material_expressions(vec(a["dye"]), "", MEL.create_material_expression(m, U.MaterialExpressionAbsorptionMediumMaterialOutput, 0, 600), "")
    else:
        m.set_editor_property("shading_model", U.MaterialShadingModel.MSM_CLEAR_COAT); put(num(a["coat"]), P.MP_CUSTOM_DATA0); put(num(.12), P.MP_CUSTOM_DATA1)
        if a["emit"]: put(vec(a["color"], a["emit"]), P.MP_EMISSIVE_COLOR)
    put(vec(a["color"]), P.MP_BASE_COLOR); put(num(a["rough"]), P.MP_ROUGHNESS); put(num(a["metal"]), P.MP_METALLIC); MEL.recompile_material(m); return m
look_at = lambda a, b: U.MathLibrary.find_look_at_rotation(U.Vector(*a), U.Vector(*b))
for N in os.environ["UE_SCENES"].split():
    s = json.load(open(os.path.join(D, N, "scene.json"))); G = "/Game/Dia/" + N; lvl = G + "/Stage"
    if EAL.does_asset_exist(lvl): lv.load_level(lvl); act.destroy_actors([a for a in act.get_all_level_actors() if not isinstance(a, (U.WorldSettings, U.Brush))])
    else: lv.new_level(lvl)
    for p in s["parts"]:
        t = U.AssetImportTask(); t.filename = os.path.join(D, N, p + ".obj"); t.destination_path = G + "/Mesh"; t.destination_name = p; t.automated = True; t.save = True; t.replace_existing = True; tools.import_asset_tasks([t])
        me = EAL.load_asset(G + "/Mesh/" + p); ns = me.get_editor_property("nanite_settings"); ns.enabled = False; U.get_editor_subsystem(U.StaticMeshEditorSubsystem).set_nanite_settings(me, ns, True); a = act.spawn_actor_from_object(me, U.Vector(0, 0, 0), Z); a.set_actor_label(p); c = a.static_mesh_component; mt = material(G + "/M_" + p, s["look"][p])
        for k in range(c.get_num_materials()): c.set_material(k, mt)
        b = me.get_bounding_box(); U.log_warning("DIA mesh %s %s %s" % (p, b.min, b.max))
    for l in s["lights"]:
        c = act.spawn_actor_from_class(U.RectLight, U.Vector(*l["at"]), look_at(l["at"], l["to"])).light_component; c.set_mobility(U.ComponentMobility.MOVABLE); c.set_editor_property("intensity_units", U.LightUnits.CANDELAS); c.set_intensity(l["cd"]); c.set_light_color(U.LinearColor(*l["color"], 1))
        c.set_editor_property("attenuation_radius", 5000); c.set_editor_property("source_width", l["size"]); c.set_editor_property("source_height", l["size"])
    sph = EAL.load_asset("/Engine/BasicShapes/Sphere"); back = act.spawn_actor_from_object(sph, U.Vector(0, 0, 0), Z); back.set_actor_scale3d(U.Vector(30, 30, 30)); bm = fresh(G + "/M_back", U.Material, U.MaterialFactoryNew()); bm.set_editor_property("shading_model", U.MaterialShadingModel.MSM_UNLIT); bm.set_editor_property("two_sided", True)
    e = lambda k, x, y, **q: [(o := MEL.create_material_expression(bm, k, x, y)), [o.set_editor_property(a, v) for a, v in q.items()]][0]
    wp = e(U.MaterialExpressionWorldPosition, -1000, 0); mk = e(U.MaterialExpressionComponentMask, -850, 0, r=False, g=False, b=True, a=False); MEL.connect_material_expressions(wp, "", mk, ""); dv = e(U.MaterialExpressionDivide, -700, 0, const_b=500.0); MEL.connect_material_expressions(mk, "", dv, "A"); ad = e(U.MaterialExpressionAdd, -550, 0, const_b=.45); MEL.connect_material_expressions(dv, "", ad, "A"); st = e(U.MaterialExpressionSaturate, -400, 0); MEL.connect_material_expressions(ad, "", st, "")
    lo, hi = e(U.MaterialExpressionConstant3Vector, -400, 150, constant=U.LinearColor(.002, .010, .022, 1)), e(U.MaterialExpressionConstant3Vector, -400, 300, constant=U.LinearColor(.010, .075, .13, 1)); li = e(U.MaterialExpressionLinearInterpolate, -200, 0); [MEL.connect_material_expressions(q, "", li, n) for q, n in ((lo, "A"), (hi, "B"), (st, "Alpha"))]; MEL.connect_material_property(li, "", P.MP_EMISSIVE_COLOR); MEL.recompile_material(bm); back.static_mesh_component.set_material(0, bm); back.static_mesh_component.set_editor_property("cast_shadow", False)
    k = s["cam"]; cam = act.spawn_actor_from_class(U.CineCameraActor, U.Vector(*k["at"]), look_at(k["at"], k["to"])); cc = cam.get_cine_camera_component(); fb = cc.get_editor_property("filmback"); fb.sensor_width, fb.sensor_height = 36.0, 20.25; cc.set_editor_property("filmback", fb); ls = cc.get_editor_property("lens_settings"); ls.min_f_stop = .1; cc.set_editor_property("lens_settings", ls)
    cc.set_editor_property("current_focal_length", k["lens"]); cc.set_editor_property("current_aperture", k["fstop"]); fs = cc.get_editor_property("focus_settings"); fs.focus_method = U.CameraFocusMethod.MANUAL; fs.manual_focus_distance = k["focus"]; cc.set_editor_property("focus_settings", fs); pp = cc.get_editor_property("post_process_settings")
    for a, v in dict(auto_exposure_method=U.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=float(os.environ.get("UE_EV", "0")), bloom_intensity=.5, vignette_intensity=.35, motion_blur_amount=0.0, path_tracing_max_bounces=24, path_tracing_samples_per_pixel=samples).items(): pp.set_editor_property(a, v); pp.set_editor_property("override_" + a, True)
    cc.set_editor_property("post_process_settings", pp)
    seq = fresh(G + "/Seq", U.LevelSequence, U.LevelSequenceFactoryNew()); seq.set_playback_start(0); seq.set_playback_end(1); bc = seq.add_possessable(cam); cut = seq.add_track(U.MovieSceneCameraCutTrack).add_section(); cut.set_range(0, 1); cut.set_camera_binding_id(seq.get_binding_id(bc))
    cfg = fresh(G + "/Cfg", U.MoviePipelinePrimaryConfig, U.MoviePipelinePrimaryConfigFactory()); add = cfg.find_or_add_setting_by_class; add(U.MoviePipelineDeferredPass_PathTracer); add(U.MoviePipelineGameOverrideSetting); add(U.MoviePipelineImageSequenceOutput_PNG); o = add(U.MoviePipelineOutputSetting)
    o.output_directory = U.DirectoryPath(os.path.join(D, "out")); o.file_name_format = N; w = int(os.environ.get("UE_W", "960")); o.output_resolution = U.IntPoint(w, w * 9 // 16); o.override_existing_output = True
    aa = add(U.MoviePipelineAntiAliasingSetting); aa.spatial_sample_count = samples; aa.temporal_sample_count = 1; aa.override_anti_aliasing = True; aa.anti_aliasing_method = U.AntiAliasingMethod.AAM_NONE; aa.engine_warm_up_count = 16; aa.render_warm_up_count = 4
    EAL.save_directory(G, only_if_is_dirty=False, recursive=True); lv.save_current_level(); U.log_warning("DIA done " + N)
