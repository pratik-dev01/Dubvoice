import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from transformers import AutoModelForSeq2SeqLM, MarianConfig

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from translate import OpusMTTranslator  # noqa: E402


class TestOpusMTModelLoading(unittest.TestCase):
    def test_legacy_bin_fallback_loads_without_none_path(self):
        config = MarianConfig(
            vocab_size=32,
            pad_token_id=0,
            eos_token_id=1,
            decoder_start_token_id=0,
            d_model=16,
            encoder_layers=1,
            decoder_layers=1,
            encoder_attention_heads=2,
            decoder_attention_heads=2,
            encoder_ffn_dim=32,
            decoder_ffn_dim=32,
        )
        expected_model = AutoModelForSeq2SeqLM.from_config(config)

        with tempfile.TemporaryDirectory() as tmpdir:
            ckpt_path = Path(tmpdir) / "pytorch_model.bin"
            # Save in legacy non-zipfile format to mirror Helsinki-NLP/opus-mt-en-hi.
            torch.save(
                expected_model.state_dict(),
                ckpt_path,
                _use_new_zipfile_serialization=False,
            )

            with (
                patch(
                    "transformers.AutoTokenizer.from_pretrained",
                    return_value=object(),
                ),
                patch(
                    "transformers.AutoConfig.from_pretrained",
                    return_value=config,
                ),
                patch(
                    "huggingface_hub.hf_hub_download",
                    return_value=str(ckpt_path),
                ),
                patch(
                    "transformers.AutoModelForSeq2SeqLM.from_pretrained",
                    side_effect=ValueError(
                        "Cannot use weights_only=True with a checkpoint that is not in the zipfile format"
                    ),
                ) as mock_from_pretrained,
            ):
                translator = OpusMTTranslator("Helsinki-NLP/opus-mt-en-hi")

                # Verify we never passed None as pretrained_model_name_or_path.
                for call in mock_from_pretrained.call_args_list:
                    if call.args:
                        self.assertIsNotNone(call.args[0])

                self.assertEqual(type(translator._model).__name__, "MarianMTModel")


if __name__ == "__main__":
    unittest.main()
