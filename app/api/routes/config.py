from pydantic import BaseModel
from fastapi import APIRouter

from app.config import get_settings

router = APIRouter()


class AdSenseConfig(BaseModel):
    clientId: str
    bannerSlot: str
    sidebarSlot: str


class AdMobConfig(BaseModel):
    appId: str
    bannerAdUnitId: str
    interstitialAdUnitId: str
    rewardedAdUnitId: str


class AdsConfigResponse(BaseModel):
    enabled: bool
    testMode: bool
    adsense: AdSenseConfig
    admob: AdMobConfig


@router.get("/ads", response_model=AdsConfigResponse)
async def get_ads_config() -> AdsConfigResponse:
    settings = get_settings()
    return AdsConfigResponse(
        enabled=settings.ads_enabled,
        testMode=settings.ads_test_mode,
        adsense=AdSenseConfig(
            clientId=settings.adsense_client_id,
            bannerSlot=settings.adsense_slot_banner,
            sidebarSlot=settings.adsense_slot_sidebar,
        ),
        admob=AdMobConfig(
            appId=settings.admob_app_id,
            bannerAdUnitId=settings.admob_banner_ad_unit_id,
            interstitialAdUnitId=settings.admob_interstitial_ad_unit_id,
            rewardedAdUnitId=settings.admob_rewarded_ad_unit_id,
        ),
    )


class AppVersionResponse(BaseModel):
    latestVersion: str
    playStoreUrl: str


@router.get("/app-version", response_model=AppVersionResponse)
async def get_app_version() -> AppVersionResponse:
    settings = get_settings()
    return AppVersionResponse(
        latestVersion=settings.latest_app_version,
        playStoreUrl=settings.play_store_url
    )
