package com.tacguns;

import static com.tacguns.AmmoType.*;
import static com.tacguns.GunType.Mode.*;
import static com.tacguns.GunType.Reload.*;

/** Все характеристики оружия. Здесь можно менять баланс. */
public enum GunType {
    // id, патрон, магазин, урон, выстр./мин, разброс от бедра, разброс в прицеле, отдача, режим,
    // перезарядка (тики), тип перезарядки, дробинки, дальность, зум, прицел, пистолет
    GLOCK17("glock17", MM9, 17, 5f, 450, 2.0f, 0.6f, 1.3f, SEMI, 32, MAG, 1, 60, 1.2f, null, true),
    USP45("usp45", ACP45, 12, 6.5f, 380, 1.8f, 0.5f, 1.8f, SEMI, 34, MAG, 1, 60, 1.2f, null, true),
    M9("m9", MM9, 15, 5.5f, 420, 1.9f, 0.55f, 1.4f, SEMI, 32, MAG, 1, 60, 1.2f, null, true),
    DEAGLE("deagle", AE50, 7, 13f, 200, 2.6f, 0.6f, 5.0f, SEMI, 40, MAG, 1, 80, 1.25f, null, true),
    REVOLVER("revolver", MAG357, 6, 12f, 150, 2.0f, 0.4f, 4.5f, SEMI, 56, REVOLVER_CYL, 1, 80, 1.25f, null, true),

    MP5("mp5", MM9, 30, 5f, 800, 2.4f, 0.8f, 0.8f, AUTO, 44, MAG, 1, 60, 1.3f, null, false),
    UMP45("ump45", ACP45, 25, 6.5f, 600, 2.5f, 0.8f, 1.2f, AUTO, 46, MAG, 1, 60, 1.3f, null, false),
    P90("p90", MM57, 50, 5f, 900, 2.6f, 0.9f, 0.7f, AUTO, 56, MAG, 1, 70, 1.3f, null, false),
    UZI("uzi", MM9, 32, 4.5f, 950, 3.2f, 1.2f, 0.9f, AUTO, 40, MAG, 1, 50, 1.2f, null, false),

    AK47("ak47", MM762X39, 30, 8.5f, 600, 2.6f, 0.45f, 1.9f, AUTO, 50, MAG, 1, 120, 1.35f, null, false),
    M4A1("m4a1", MM556, 30, 7f, 750, 2.2f, 0.3f, 1.2f, AUTO, 46, MAG, 1, 120, 1.5f, null, false),
    M16A4("m16a4", MM556, 30, 7.5f, 700, 2.3f, 0.25f, 1.1f, AUTO, 48, MAG, 1, 140, 1.4f, null, false),
    SCAR_H("scar_h", MM762X51, 20, 10f, 550, 2.5f, 0.35f, 2.2f, AUTO, 48, MAG, 1, 140, 1.5f, null, false),
    AUG("aug", MM556, 30, 7f, 700, 2.3f, 0.2f, 1.1f, AUTO, 52, MAG, 1, 140, 2.2f, null, false),
    FAMAS("famas", MM556, 25, 6.5f, 900, 2.4f, 0.4f, 1.0f, AUTO, 50, MAG, 1, 110, 1.4f, null, false),

    AWP("awp", LAPUA338, 5, 30f, 40, 6.0f, 0.02f, 7.0f, BOLT, 70, MAG, 1, 220, 5.0f, "scope_mil", false),
    SVD("svd", MM762X51, 10, 17f, 160, 4.5f, 0.08f, 4.0f, SEMI, 56, MAG, 1, 200, 4.0f, "scope_pso", false),
    KAR98K("kar98k", MM762X51, 5, 19f, 50, 4.0f, 0.1f, 5.0f, BOLT, 18, SHELL, 1, 180, 1.6f, null, false),

    M870("m870", GAUGE12, 8, 3.2f, 70, 4.5f, 3.2f, 6.0f, PUMP, 14, SHELL, 9, 40, 1.2f, null, false),
    SAIGA12("saiga12", GAUGE12, 8, 2.6f, 240, 5.5f, 4.0f, 4.0f, SEMI, 50, MAG, 8, 35, 1.2f, null, false),
    M249("m249", MM556, 100, 6.5f, 750, 3.5f, 1.0f, 1.1f, AUTO, 130, MAG, 1, 110, 1.3f, null, false);

    public enum Mode { AUTO, SEMI, PUMP, BOLT }

    public enum Reload { MAG, SHELL, REVOLVER_CYL }

    public final String id;
    public final AmmoType ammo;
    public final int magSize;
    public final float damage;
    public final int rpm;
    public final float spreadHip;
    public final float spreadAim;
    public final float recoil;
    public final Mode mode;
    public final int reloadTicks;
    public final Reload reload;
    public final int pellets;
    public final int range;
    public final float zoom;
    public final String scope;
    public final boolean pistol;

    GunType(String id, AmmoType ammo, int magSize, float damage, int rpm, float spreadHip, float spreadAim,
            float recoil, Mode mode, int reloadTicks, Reload reload, int pellets, int range, float zoom,
            String scope, boolean pistol) {
        this.id = id;
        this.ammo = ammo;
        this.magSize = magSize;
        this.damage = damage;
        this.rpm = rpm;
        this.spreadHip = spreadHip;
        this.spreadAim = spreadAim;
        this.recoil = recoil;
        this.mode = mode;
        this.reloadTicks = reloadTicks;
        this.reload = reload;
        this.pellets = pellets;
        this.range = range;
        this.zoom = zoom;
        this.scope = scope;
        this.pistol = pistol;
    }

    /** Пауза между выстрелами в тиках (может быть дробной). */
    public float delay() {
        return 1200f / rpm;
    }
}
