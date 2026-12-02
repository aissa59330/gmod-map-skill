-- PHOTOS AUTOMATIQUES de oricon_test (LOCAL UNIQUEMENT : copié puis retiré par Claude, jamais publié).
-- Téléporte le joueur sur chaque point de vue (hauteur au-dessus du sol), capture l'écran en JPG et note les FPS.
local DIR = "or_photos"
-- n, caméra (x, y, hauteur au-dessus du sol), cible (x, y, hauteur au-dessus du sol)
local VIEWS = {
    {"01_temple_loin", -7600, 2800, 700, -10400, 5000, 600},
    {"02_temple_sol", -8700, 3700, 70, -10400, 5000, 500},
    {"03_temple_ouest", -12800, 7200, 300, -10400, 5000, 400},
    {"04_temple_dessus", -10400, 1800, 1800, -10400, 5000, 0},
    {"05_tente_dome", -8400, 3500, 70, -8880, 3860, 100},
    {"06_tente_dome_int", -8880, 3860, 60, -9080, 3860, 60},
    {"07_camp_est", 10200, 3600, 600, 7600, 5300, 100},
    {"08_camp_est_sol", 7300, 4900, 70, 6580, 5574, 200},
    {"09_bunker_dome_int", 6580, 5574, 60, 6800, 5574, 60},
    {"10_guerite_int", 7437, 6191, 60, 7637, 6191, 60},
    {"11_tente_ouverte", 7983, 6013, 60, 7783, 6013, 60},
    {"12_poste_minier", 3800, 8200, 600, 1400, 10200, 100},
    {"13_poste_sol", 2900, 9200, 70, 1400, 10200, 200},
    {"14_tente_grande_int", 2126, 10971, 60, 1926, 10971, 60},
    {"15_hameau_grotte", -2500, 6000, 500, -5000, 7900, 100},
    {"16_hameau_sol", -3600, 7000, 70, -5000, 7900, 200},
    {"17_maison_tour_int", -5654, 8684, 60, -5854, 8684, 60},
    {"18_bourg_so", -6400, -4400, 600, -9200, -6300, 100},
    {"19_tour_guet", -9700, -5000, 70, -10218, -5569, 300},
}
local function sol(x, y)
    local tr = util.TraceLine({start = Vector(x, y, 6000), endpos = Vector(x, y, -3000), mask = MASK_SOLID_BRUSHONLY})
    return tr.HitPos.z
end
if SERVER then
    util.AddNetworkString("or_photo")
    hook.Add("PlayerInitialSpawn", "or_photos_start", function(ply)
        if game.GetMap() ~= "oricon_test" then return end
        file.CreateDir(DIR)
        -- diagnostic local : data/or_photos/cmd.txt = commandes client à lancer (ex. "mat_fullbright 1"), solo seulement
        local cmd = file.Read(DIR .. "/cmd.txt", "DATA")
        if cmd and game.SinglePlayer() then
            RunConsoleCommand("sv_cheats", "1")
            timer.Simple(15, function() if IsValid(ply) then for l in string.gmatch(cmd, "[^%c]+") do ply:ConCommand(l) end end end)
        end
        local t = 25
        for _, v in ipairs(VIEWS) do
            timer.Simple(t, function()
                if not IsValid(ply) then return end
                ply:StripWeapons()
                ply:SetMoveType(MOVETYPE_NOCLIP)
                local p = Vector(v[2], v[3], sol(v[2], v[3]) + v[4])
                local c = Vector(v[5], v[6], sol(v[5], v[6]) + v[7])
                ply:SetPos(p - Vector(0, 0, 64))
                ply:SetEyeAngles((c - p):Angle())
            end)
            timer.Simple(t + 5, function()
                if IsValid(ply) then net.Start("or_photo") net.WriteString(v[1]) net.Send(ply) end
            end)
            t = t + 7
        end
        timer.Simple(t + 3, function() file.Write(DIR .. "/done.txt", "ok") end)
    end)
else
    local pending
    local ft = {}
    net.Receive("or_photo", function() pending = net.ReadString() end)
    hook.Add("Think", "or_photos_fps", function()
        table.insert(ft, FrameTime())
        if #ft > 120 then table.remove(ft, 1) end
    end)
    hook.Add("HUDShouldDraw", "or_photos_nohud", function() return false end)
    hook.Add("PostRender", "or_photos_capture", function()
        if not pending then return end
        local name = pending
        pending = nil
        local s = 0
        for _, f in ipairs(ft) do s = s + f end
        local fps = (#ft > 0 and s > 0) and math.Round(#ft / s) or 0
        local data = render.Capture({format = "jpeg", quality = 90, x = 0, y = 0, w = ScrW(), h = ScrH()})
        file.CreateDir(DIR)
        if data then file.Write(DIR .. "/" .. name .. ".jpg", data) end
        file.Append(DIR .. "/fps.txt", name .. " " .. fps .. "\n")
    end)
end
