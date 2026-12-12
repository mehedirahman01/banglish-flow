"""Low-memory conversion of the Whisper audio encoder. Phases: convert | check"""
import glob, json, os, sys, subprocess, shutil, time
import numpy as np, torch
R=os.path.expanduser(os.environ.get('BANGLISH_MODELS_DIR') or '~/BanglishModels'); OUT=R+'/mozilla-ai_whisper-large-v3-turbo-bn-ane'; REF=R+'/.tmp/encoder_ref_ane.npz'
d=glob.glob(R+'/.hf-cache/hub/models--mozilla*/snapshots/*/')[0]
pkg=OUT+'/AudioEncoder.mlpackage'
import coremltools as ct
from argmaxtools import _sdpa, test_utils as atu
from argmaxtools.test_utils import compute_psnr
torch.set_grad_enabled(False)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
if sys.argv[1]=='convert':
    from safetensors import safe_open
    from transformers import WhisperConfig
    from transformers.models.whisper.modeling_whisper import WhisperEncoder
    from whisperkit import audio_encoder, test_utils
    audio_encoder.SDPA_IMPL=getattr(_sdpa,os.environ.get('SDPA','Cat'))
    cfg=WhisperConfig.from_pretrained(d); p='model.encoder.'
    with safe_open(d+'model.safetensors','pt') as f:
        sd={k[len(p):]:f.get_tensor(k) for k in f.keys() if k.startswith(p)}
    log('dtype on disk',next(iter(sd.values())).dtype)
    if next(iter(sd.values())).dtype!=torch.float32: sd={k:v.float() for k,v in sd.items()}
    torch.manual_seed(0)
    a,h=test_utils._prepare_test_inputs_for_encoder(embed_dim=cfg.d_model,batch_size=1,melspectrogram_seq_len=cfg.max_source_positions*2,n_mels=cfg.num_mel_bins,num_layers=cfg.encoder_layers)
    with torch.device('meta'): m=WhisperEncoder(cfg)
    m.load_state_dict(sd,assign=True); m=m.eval()
    ref=m(**h)[0].transpose(1,2).clone(); del m; log('original encoder done')
    with torch.device('meta'): m=audio_encoder.WhisperAudioEncoder(cfg)
    m.load_state_dict(sd,assign=True); m=m.eval(); del sd
    bad=[n for n,t in list(m.named_parameters())+list(m.named_buffers()) if t.is_meta]; assert not bad,bad
    out=m(**a).squeeze(2); log('torch2torch PSNR %.1f'%compute_psnr(ref,out))
    assert compute_psnr(ref,out)>35
    ci=atu._create_coreml_inputs(a); np.savez(REF,out=out.numpy(),**{'in_'+k:v for k,v in ci.items()}); del ref,out
    tr=torch.jit.trace(m,example_kwarg_inputs=a); del m; log('traced; converting')
    x=ct.convert(tr,inputs=[ct.TensorType(k,shape=v.shape,dtype=v.dtype) for k,v in ci.items()],
        outputs=[ct.TensorType('encoder_output_embeds',dtype=atu.TEST_COREML_IO_FLOAT_DTYPE)],
        minimum_deployment_target=atu.TEST_MIN_DEPLOYMENT_TARGET,compute_units=atu.TEST_COMPUTE_UNIT,
        compute_precision=atu.TEST_COREML_PRECISION,skip_model_load=True)
    del tr; log('converted; saving'); x.save(pkg); log('SAVED',pkg)
else:
    z=np.load(REF)
    m=ct.models.CompiledMLModel(OUT+'/AudioEncoder.mlmodelc',compute_units=getattr(ct.ComputeUnit,sys.argv[2]))
    o=m.predict({k[3:]:z[k] for k in z.files if k.startswith('in_')})['encoder_output_embeds']
    s=compute_psnr(torch.from_numpy(z['out']).float(),torch.from_numpy(o).float().squeeze()[None] if z['out'].ndim==3 else torch.from_numpy(o).float().squeeze())
    log('torch2coreml PSNR %.1f'%s, 'PASS' if s>35 else 'FAIL')
