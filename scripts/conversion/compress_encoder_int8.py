"""Stores encoder weights as 8-bit so it is small enough for the Neural Engine. args: in.mlpackage out.mlpackage"""
import sys, coremltools as ct, coremltools.optimize.coreml as cto
m=ct.models.MLModel(sys.argv[1],skip_model_load=True)
c=cto.OptimizationConfig(global_config=cto.OpLinearQuantizerConfig(mode='linear_symmetric',weight_threshold=2048))
cto.linear_quantize_weights(m,config=c).save(sys.argv[2])
