package com.group_finity.mascot.environment;

import com.group_finity.mascot.Main;
import com.group_finity.mascot.Mascot;

import java.awt.Point;

/**
 * Patched copy of MascotEnvironment from DesktopPet.jar (2026-11-15):
 * prevents Fall.tick()'s speculative -80..0 floor probe (ignoreSeparator=true)
 * from switching currentWorkArea from screen back to workArea when the mascot is
 * falling inside the taskbar area (between workArea.bottom and screen.bottom).
 */
public class MascotEnvironment {
    private final Environment impl;
    private final Mascot mascot;
    private Area currentWorkArea;

    public MascotEnvironment(final Mascot mascot) {
        this.impl = com.group_finity.mascot.platform.NativeFactory.getInstance().getEnvironment();
        this.mascot = mascot;
    }

    public Area getWorkArea() {
        return getWorkArea(false);
    }

    public Area getWorkArea(final boolean ignoreSettings) {
        final Point anchor = mascot.getAnchor();
        Area workArea = null;

        if (currentWorkArea != null) {
            if (ignoreSettings || Main.getInstance().getSettings().multiscreen) {
                workArea = impl.getWorkAreaAt(anchor);
                if (currentWorkArea != workArea
                        && currentWorkArea.contains(workArea)
                        && workArea.contains(anchor)) {
                    currentWorkArea = workArea;
                    return currentWorkArea;
                }
            }
            if (currentWorkArea.contains(anchor)) {
                return currentWorkArea;
            }
        }

        if (workArea == null) {
            workArea = impl.getWorkAreaAt(anchor);
        }
        if (workArea.contains(anchor)) {
            currentWorkArea = workArea;
            return currentWorkArea;
        }

        for (final Area area : impl.getScreens()) {
            if (area.contains(anchor)) {
                currentWorkArea = area;
                return currentWorkArea;
            }
        }

        currentWorkArea = workArea;
        return currentWorkArea;
    }

    public void refreshWorkArea() {
        getWorkArea(true);
    }

    public Area getScreen() {
        return impl.getScreen();
    }

    public ComplexArea getComplexScreen() {
        return impl.getComplexScreen();
    }

    public Border getCeiling() {
        return getCeiling(false);
    }

    public Border getCeiling(final boolean ignoreSeparator) {
        final Point anchor = mascot.getAnchor();
        final Area activeIE = getActiveIE();
        final Border ieCeiling = activeIE.getBottomBorder();
        if (ieCeiling.isOn(anchor)) {
            return ieCeiling;
        }
        final Area workArea = getWorkArea();
        final Border workAreaCeiling = workArea.getTopBorder();
        if (workAreaCeiling.isOn(anchor)) {
            if (!ignoreSeparator || isScreenTopBottom(anchor)) {
                return workAreaCeiling;
            }
        }
        return NotOnBorder.INSTANCE;
    }

    public Border getFloor() {
        return getFloor(false);
    }

    public Border getFloor(final boolean ignoreSeparator) {
        final Point anchor = mascot.getAnchor();
        final Area activeIE = getActiveIE();
        final Border ieFloor = activeIE.getTopBorder();
        if (ieFloor.isOn(anchor)) {
            return ieFloor;
        }
        // PATCH 2026-11-15 (DesktopPet project): during Fall.tick()'s -80..0 lookback probe
        // (ignoreSeparator=true), keep currentWorkArea instead of re-evaluating getWorkArea()
        // on probed points, so a mascot inside the taskbar lands at screen.bottom rather than
        // snapping back up to workArea.bottom.
        final Area workArea = (ignoreSeparator && currentWorkArea != null) ? currentWorkArea : getWorkArea();
        final Border workAreaFloor = workArea.getBottomBorder();
        if (workAreaFloor.isOn(anchor)) {
            if (!ignoreSeparator || isScreenTopBottom(anchor)) {
                return workAreaFloor;
            }
        }
        return NotOnBorder.INSTANCE;
    }

    public Border getWall() {
        return getWall(false);
    }

    public Border getWall(final boolean ignoreSeparator) {
        final boolean lookRight = mascot.isLookRight();
        final Point anchor = mascot.getAnchor();
        final Area activeIE = getActiveIE();
        final Border ieWall = lookRight ? activeIE.getLeftBorder() : activeIE.getRightBorder();
        if (ieWall.isOn(anchor)) {
            return ieWall;
        }
        final Area workArea = getWorkArea();
        final Border workAreaWall = lookRight ? workArea.getRightBorder() : workArea.getLeftBorder();
        if (workAreaWall.isOn(anchor)) {
            if (!ignoreSeparator || isScreenLeftRight(anchor)) {
                return workAreaWall;
            }
        }
        return NotOnBorder.INSTANCE;
    }

    public Area getActiveIE() {
        final Area activeWindow = impl.getActiveWindow();
        if (currentWorkArea != null
                && !Main.getInstance().getSettings().multiscreen
                && !currentWorkArea.intersects(activeWindow)) {
            return new Area();
        }
        return activeWindow;
    }

    public String getActiveIETitle() {
        return impl.getActiveWindowTitle();
    }

    public long getActiveWindowId() {
        return impl.getActiveWindowId();
    }

    public void moveActiveIE(final Point point) {
        impl.moveActiveWindow(point);
    }

    public void moveActiveIE(final int x, final int y) {
        impl.moveActiveWindow(x, y);
    }

    public void restoreIE() {
        impl.restoreWindows();
    }

    public Location getCursor() {
        return impl.getCursor();
    }

    private boolean isScreenTopBottom(final Point anchor) {
        int count = 0;
        for (final Area area : impl.getScreens()) {
            if (area.getTopBorder().isOn(anchor)) {
                count++;
            }
            if (area.getBottomBorder().isOn(anchor)) {
                count++;
            }
        }
        if (count == 0) {
            for (final Area area : impl.getComplexWorkArea().getAreas()) {
                if (area.getTopBorder().isOn(anchor)) {
                    count++;
                }
                if (area.getBottomBorder().isOn(anchor)) {
                    count++;
                }
            }
        }
        return count == 1;
    }

    private boolean isScreenLeftRight(final Point anchor) {
        int count = 0;
        for (final Area area : impl.getScreens()) {
            if (area.getLeftBorder().isOn(anchor)) {
                count++;
            }
            if (area.getRightBorder().isOn(anchor)) {
                count++;
            }
        }
        if (count == 0) {
            for (final Area area : impl.getComplexWorkArea().getAreas()) {
                if (area.getLeftBorder().isOn(anchor)) {
                    count++;
                }
                if (area.getRightBorder().isOn(anchor)) {
                    count++;
                }
            }
        }
        return count == 1;
    }
}
