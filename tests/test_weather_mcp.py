"""Test cases for weather_mcp.py

このテストファイルは、weather_mcp.pyのC1カバレッジ(全分岐網羅)を達成する正常系テストです。
pytestとrespx(httpxモック用)を使用しています。

FastMCPの@mcp.tool()デコレータでラップされた関数は、FunctionToolオブジェクトになります。
元の関数にアクセスするには、.fn 属性を使用します。
"""
import pytest
import httpx
from unittest.mock import AsyncMock, Mock, patch
from src.weather_mcp import get_current_weather, get_weather_forecast, search_location

# FastMCPツールオブジェクトから元の関数を取り出す
get_current_weather_fn = get_current_weather.fn
get_weather_forecast_fn = get_weather_forecast.fn
search_location_fn = search_location.fn


class TestGetCurrentWeather:
    """get_current_weather関数のテストクラス"""

    @pytest.mark.asyncio
    async def test_get_current_weather_success(self):
        """現在の天気情報を正常に取得できることをテスト"""
        # テスト用のモックレスポンス
        mock_response = {
            "current": {
                "temperature_2m": 20.5,
                "relative_humidity_2m": 65,
                "precipitation": 0.0,
                "weather_code": 1,
                "wind_speed_10m": 3.5,
                "time": "2025-11-29T10:00"
            }
        }

        # httpx.AsyncClientをモック
        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            # テスト実行
            result = await get_current_weather_fn(
                latitude=35.6762,
                longitude=139.6503,
                timezone="Asia/Tokyo"
            )

            # 検証
            assert result["latitude"] == 35.6762
            assert result["longitude"] == 139.6503
            assert result["timezone"] == "Asia/Tokyo"
            assert result["temperature"] == 20.5
            assert result["humidity"] == 65
            assert result["precipitation"] == 0.0
            assert result["weather_code"] == 1
            assert result["wind_speed"] == 3.5
            assert result["time"] == "2025-11-29T10:00"

            # APIが正しいパラメータで呼ばれたことを確認
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert call_args[0][0] == "https://api.open-meteo.com/v1/forecast"
            assert call_args[1]["params"]["latitude"] == 35.6762
            assert call_args[1]["params"]["longitude"] == 139.6503
            assert call_args[1]["params"]["timezone"] == "Asia/Tokyo"

    @pytest.mark.asyncio
    async def test_get_current_weather_missing_fields(self):
        """一部のフィールドが欠けている場合でもNoneで返されることをテスト"""
        # 一部のフィールドが欠けているモックレスポンス
        mock_response = {
            "current": {
                "temperature_2m": 15.0,
                # 他のフィールドは意図的に省略
            }
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await get_current_weather_fn(35.6762, 139.6503)

            # 欠けているフィールドはNoneになる
            assert result["temperature"] == 15.0
            assert result["humidity"] is None
            assert result["precipitation"] is None
            assert result["weather_code"] is None
            assert result["wind_speed"] is None
            assert result["time"] is None


class TestGetWeatherForecast:
    """get_weather_forecast関数のテストクラス"""

    @pytest.mark.asyncio
    async def test_get_weather_forecast_success_default_days(self):
        """デフォルト7日間の天気予報を正常に取得できることをテスト"""
        mock_response = {
            "daily": {
                "time": ["2025-11-29", "2025-11-30", "2025-12-01", "2025-12-02", "2025-12-03", "2025-12-04", "2025-12-05"],
                "weather_code": [1, 2, 3, 1, 0, 1, 2],
                "temperature_2m_max": [22.0, 23.5, 21.0, 24.5, 25.0, 23.0, 22.5],
                "temperature_2m_min": [15.0, 16.0, 14.5, 16.5, 17.0, 16.0, 15.5],
                "precipitation_sum": [0.0, 2.5, 5.0, 0.0, 0.0, 1.0, 0.5],
                "wind_speed_10m_max": [10.5, 12.0, 15.0, 8.5, 7.0, 9.0, 11.0]
            }
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await get_weather_forecast_fn(
                latitude=35.6762,
                longitude=139.6503
            )

            # 検証
            assert result["latitude"] == 35.6762
            assert result["longitude"] == 139.6503
            assert result["timezone"] == "Asia/Tokyo"
            assert result["forecast_days"] == 7
            assert len(result["dates"]) == 7
            assert len(result["temperature_max"]) == 7
            assert len(result["temperature_min"]) == 7
            assert len(result["precipitation_sum"]) == 7
            assert len(result["weather_codes"]) == 7
            assert len(result["wind_speed_max"]) == 7

            # APIパラメータ確認
            call_args = mock_get.call_args
            assert call_args[1]["params"]["forecast_days"] == 7

    @pytest.mark.asyncio
    async def test_get_weather_forecast_custom_days(self):
        """カスタム日数(3日間)の天気予報を正常に取得できることをテスト(分岐カバレッジ: days < 1 or days > 16の正常ケース)"""
        mock_response = {
            "daily": {
                "time": ["2025-11-29", "2025-11-30", "2025-12-01"],
                "weather_code": [1, 2, 3],
                "temperature_2m_max": [22.0, 23.5, 21.0],
                "temperature_2m_min": [15.0, 16.0, 14.5],
                "precipitation_sum": [0.0, 2.5, 5.0],
                "wind_speed_10m_max": [10.5, 12.0, 15.0]
            }
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await get_weather_forecast_fn(
                latitude=35.6762,
                longitude=139.6503,
                days=3,
                timezone="America/New_York"
            )

            assert result["forecast_days"] == 3
            assert result["timezone"] == "America/New_York"
            assert len(result["dates"]) == 3

    @pytest.mark.asyncio
    async def test_get_weather_forecast_boundary_days_min(self):
        """境界値テスト: days=1の場合(分岐カバレッジ: days >= 1の境界)"""
        mock_response = {
            "daily": {
                "time": ["2025-11-29"],
                "weather_code": [1],
                "temperature_2m_max": [22.0],
                "temperature_2m_min": [15.0],
                "precipitation_sum": [0.0],
                "wind_speed_10m_max": [10.5]
            }
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await get_weather_forecast_fn(35.6762, 139.6503, days=1)

            assert result["forecast_days"] == 1
            assert len(result["dates"]) == 1

    @pytest.mark.asyncio
    async def test_get_weather_forecast_boundary_days_max(self):
        """境界値テスト: days=16の場合(分岐カバレッジ: days <= 16の境界)"""
        mock_response = {
            "daily": {
                "time": ["2025-11-29"] * 16,
                "weather_code": [1] * 16,
                "temperature_2m_max": [22.0] * 16,
                "temperature_2m_min": [15.0] * 16,
                "precipitation_sum": [0.0] * 16,
                "wind_speed_10m_max": [10.5] * 16
            }
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await get_weather_forecast_fn(35.6762, 139.6503, days=16)

            assert result["forecast_days"] == 16
            assert len(result["dates"]) == 16


class TestSearchLocation:
    """search_location関数のテストクラス"""

    @pytest.mark.asyncio
    async def test_search_location_success_with_results(self):
        """都市検索が成功し、結果が返されることをテスト(分岐カバレッジ: results が存在)"""
        mock_response = {
            "results": [
                {
                    "name": "Tokyo",
                    "country": "Japan",
                    "latitude": 35.6762,
                    "longitude": 139.6503,
                    "timezone": "Asia/Tokyo",
                    "population": 13960000
                },
                {
                    "name": "Tokyo",
                    "country": "United States",
                    "latitude": 35.6762,
                    "longitude": -97.3831,
                    "timezone": "America/Chicago",
                    "population": 50000
                }
            ]
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await search_location_fn("Tokyo")

            # 検証
            assert result["query"] == "Tokyo"
            assert result["count"] == 2
            assert len(result["locations"]) == 2

            # 最初の結果を確認
            first_location = result["locations"][0]
            assert first_location["name"] == "Tokyo"
            assert first_location["country"] == "Japan"
            assert first_location["latitude"] == 35.6762
            assert first_location["longitude"] == 139.6503
            assert first_location["timezone"] == "Asia/Tokyo"
            assert first_location["population"] == 13960000

            # APIパラメータ確認
            call_args = mock_get.call_args
            assert call_args[0][0] == "https://geocoding-api.open-meteo.com/v1/search"
            assert call_args[1]["params"]["name"] == "Tokyo"
            assert call_args[1]["params"]["count"] == 5
            assert call_args[1]["params"]["language"] == "ja"

    @pytest.mark.asyncio
    async def test_search_location_no_results(self):
        """都市が見つからない場合のテスト(分岐カバレッジ: results が空)"""
        mock_response = {
            "results": []
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await search_location_fn("NonExistentCity12345")

            # エラーメッセージが返されることを確認
            assert "error" in result
            assert result["error"] == "City 'NonExistentCity12345' not found"

    @pytest.mark.asyncio
    async def test_search_location_missing_results_key(self):
        """resultsキーが存在しない場合のテスト(分岐カバレッジ: resultsが None)"""
        mock_response = {}  # resultsキーなし

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await search_location_fn("TestCity")

            # 空のresultsとして扱われ、エラーメッセージが返される
            assert "error" in result
            assert result["error"] == "City 'TestCity' not found"

    @pytest.mark.asyncio
    async def test_search_location_partial_data(self):
        """一部のフィールドが欠けている場合でも処理できることをテスト"""
        mock_response = {
            "results": [
                {
                    "name": "Osaka",
                    "country": "Japan",
                    "latitude": 34.6937,
                    "longitude": 135.5023,
                    # timezone と population は意図的に省略
                }
            ]
        }

        with patch('httpx.AsyncClient') as mock_client:
            mock_get = AsyncMock()
            # responseオブジェクトのモック(json()とraise_for_status()は同期メソッド)
            mock_response_obj = Mock()
            mock_response_obj.json.return_value = mock_response
            mock_response_obj.raise_for_status = Mock()

            mock_get.return_value = mock_response_obj
            mock_client.return_value.__aenter__.return_value.get = mock_get

            result = await search_location_fn("Osaka")

            assert result["count"] == 1
            location = result["locations"][0]
            assert location["name"] == "Osaka"
            assert location["country"] == "Japan"
            assert location["latitude"] == 34.6937
            assert location["longitude"] == 135.5023
            assert location["timezone"] is None
            assert location["population"] is None
